# Multi-component cloud native application

Készítette: Sréter Ákos Ádám (I0ORQ8)  
Namespace: i0orq8  
GitHub: https://github.com/heloheloSzia12345/Multi-component-cloud-native-application

## 1. Alkalmazás áttekintése

Ez a beadandó egy kétszintű webalkalmazás Kubernetesben, amihez tartozik egy terhelésgenerátor, HPA és Helm chart is. Minden komponens az `i0orq8` namespace-ben fut:

- **Nginx frontend (`nginx-frontend`):** kiszolgál egy egyszerű HTML oldalt, és továbbítja az `/api/*` meg a `/health` kéréseket a Python backendnek.
- **Python backend (`python-backend`):** Flask alapú API (`APP_MODE=server`), alapból 2 replikával fut, amit a HPA 2 és 5 között tud skálázni.
- **Load generator (`python-load-generator`):** ugyanazt a Python Docker image-et használja (`APP_MODE=load-generator`), és folyamatosan hívja a backend `/api/compute` végpontját, hogy terhelést csináljon.

Végpontok:
- `/` - HTML oldal (Nginx)
- `/api/message` - egyszerű JSON üzenet
- `/api/info` - visszaadja a pod nevét (`hostname`) és a verziót
- `/api/compute` - CPU-igényes számítás (`seconds` paraméterrel, max 15 mp)
- `/health` - HTTP 200 (readiness és liveness probe-hoz)

## 2. Architektúra

```text
Böngésző / curl
   | (NodePort: 31847)
   v
nginx-frontend
   | (ClusterIP: http://python-backend:8080)
   v
python-backend (Service -> Podok, 2-5 replika, HPA)
   ^
   | (közvetlen HTTP kérések)
python-load-generator (Pod, 1 replika, ConfigMap)
```

Az Nginx és a load generator is a `http://python-backend:8080` Service DNS-néven keresztül kommunikál a backenddel.

## 3. Docker image készítése

A backend és a load generator közös image-et használ (`sreterakos/python-app`), a módot az `APP_MODE` környezeti változó dönti el. A buildelés és feltöltés:

```bash
cd python-app
docker build -t sreterakos/python-app:2.0 .
docker push sreterakos/python-app:2.0
```

Az Nginxhez a hivatalos image-et használtam, a konfig és az `index.html` ConfigMapből van becsatolva.

## 4. Kubernetes telepítés

Mivel a megosztott klaszteren a podok nem indultak el, a tesztelést saját Docker Desktop Kubernetes klaszteren csináltam meg (Metrics Serverrel).

```bash
kubectl create namespace i0orq8
kubectl apply -f k8s/
kubectl get all -n i0orq8
```

A frontend a `http://localhost:31847` címen érhető el (vagy port-forwarddal: `kubectl port-forward svc/nginx-frontend 31847:80 -n i0orq8`).

## 5. Terhelésgenerálás

A load generator a `load-generator-config` ConfigMapből kapja a beállításait:
- `BACKEND_URL`: `http://python-backend:8080`
- `REQUEST_INTERVAL`: várakozási idő a kéréscsomagok között (mp)
- `COMPUTE_DURATION`: egy számítás ideje (mp)
- `CONCURRENT_REQUESTS`: párhuzamos kérések száma

ConfigMap módosítás után újra kell indítani a deploymentet, hogy érvényesüljön:
```bash
kubectl rollout restart deployment/python-load-generator -n i0orq8
```

A három kipróbált terhelés (2 backend poddal):
- **Alacsony** (`10`, `1`, `1`): ~34-38m CPU
- **Közepes** (`3`, `5`, `3`): ~306-321m CPU
- **Magas** (`1`, `10`, `10`): ~445-459m CPU

## 6. Erőforrás-kezelés

Beállított CPU és memória request/limit értékek:

| Komponens | CPU req / limit | Memória req / limit |
| --- | --- | --- |
| python-backend | 100m / 500m | 128Mi / 256Mi |
| nginx-frontend | 50m / 250m | 64Mi / 128Mi |
| python-load-generator | 50m / 200m | 64Mi / 128Mi |

Fogyasztás ellenőrzése: `kubectl top pods -n i0orq8`

Kérdések és válaszok:
- **What is the difference between CPU requests and CPU limits?**  
  A request a konténer számára garantált (lefoglalt) CPU-erőforrás, a limit pedig az a maximális erőforrás, amelyet a konténer használhat.
- **What happens when a container tries to consume more CPU than its limit?**  
  A konténert nem állítják le, hanem lelassítják (throttling): a cgroups (CFS quota) segítségével korlátozzák a felhasználható CPU-időt.
- **What happens when a container exceeds its memory limit?**  
  Mivel a memória nem összenyomható erőforrás, a konténer folyamatát az OOM killer leállítja, majd a kubelet újraindítja.
- **Why are CPU requests important for HPA?**  
  Azért, mert a HPA a százalékos CPU-kihasználtságot a CPU requesthez viszonyítva számolja.
- **Which component should consume most of the CPU during the high-load experiment?**  
  A python-backendnek, mert ez végzi a CPU-intenzív számítást. Az nginx-frontend és a python-load-generator csak keveset fogyaszt.

## 7. Horizontal Pod Autoscaling (HPA)

A `python-hpa` a `python-backend` deploymentet skálázza 2 és 5 replika között, 50%-os CPU célkihasználtsággal.

Ellenőrzés:
```bash
kubectl get hpa -n i0orq8
kubectl describe hpa python-hpa -n i0orq8
```

A tesztek során alacsony terhelésnél 2 pod futott (20%/50%), magas terhelésnél felszökött 5-re (328%/50%), majd miután visszavettem a terhelést, pár perc után visszament 2-re (32%/50%).

- **Explain the relationship between CPU requests, CPU utilization, and HPA scaling.**  
  A HPA a Metrics Servertől lekéri a podok CPU-fogyasztását, és elosztja a CPU requesttel, így kapja meg a kihasználtság (utilization) értékét. Ha az átlagos kihasználtság a beállított cél (50%) fölé megy, a HPA növeli a replikák számát, legfeljebb a maxReplicas értékéig; ha alá csökken, egy idő után csökkenti, de nem a minReplicas alá.

## 8. Hibatűrés

Kipróbáltam, hogy kézzel törlök egy `python-backend` és egy `nginx-frontend` podot is (`kubectl delete pod <pod> -n i0orq8`). Mindkét esetben a Kubernetes szinte azonnal indított egy új podot helyettük, és az alkalmazás tovább működött (az Nginx törlésénél a port-forwardot újra kellett indítani).

Kérdések és válaszok:
- **What is the role of a Deployment?**  
  Deklaratívan leírja az alkalmazás kívánt állapotát (például melyik image-et és hány replikát használjon), a podok számát pedig a ReplicaSeten keresztül tartja fenn. A rolling update-eket is a Deployment kezeli.
- **What is the role of a ReplicaSet?**  
  Folyamatosan figyeli, hogy a kívánt számú pod fusson; ha egy pod leáll vagy törlődik, azonnal indít helyette egy újat.
- **What is the role of a Service?**  
  Stabil hálózati végpontot (állandó IP-címet és DNS-nevet) biztosít a podok előtt, és terheléselosztóként szétosztja közöttük a kéréseket.
- **Why does deleting a Pod not permanently break the application?**  
  Mert a Deployment és a ReplicaSet azonnal pótolja a kiesett podot, a Service pedig közben az egészséges podok felé irányítja a kéréseket.
- **What happens to the HPA replica count when a Python Pod is deleted?**  
  A HPA által beállított kívánt replikaszám nem változik, a ReplicaSet pótolja a hiányzó podot. Legfeljebb a megmaradt podok CPU-terhelése nő meg ideiglenesen.

## 9. Helm

A teljes alkalmazás be van csomagolva a `./helm/webapp` chartba, a főbb beállítások a `values.yaml`-ban módosíthatók.

Ellenőrzés:
```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace i0orq8
```

Telepítés és frissítés a scripttel:
```bash
./deploy.sh
```

Állapot és eltávolítás:
```bash
helm list -n i0orq8
helm status webapp -n i0orq8
helm uninstall webapp -n i0orq8
```

A `helm uninstall` eltávolítja a chart által létrehozott összes erőforrást (a Deploymenteket a hozzájuk tartozó ReplicaSetekkel és podokkal, a Service-eket, a ConfigMap-eket és a HPA-t). A namespace-t viszont nem törli, mert azt a `--create-namespace` kapcsoló hozta létre, nem a chart része, így nem tartozik a release-hez.

## 10. Teszteredmények

Az alábbi teszteket a PDF dokumentációban a feladat során megcsináltam, és screenshotok is vannak róluk.

| # | Teszt | Állapot |
| --- | --- | --- |
| 1 | Frontend elérése (`/`) | Tesztelve |
| 2 | `/api/message` hívása | Tesztelve |
| 3 | `/api/info` többszöri hívása | Tesztelve |
| 4 | `/api/compute` hívása | Tesztelve |
| 5 | Backend replikák ellenőrzése (min. 2 pod) | Tesztelve |
| 6 | Erőforrás-fogyasztás ellenőrzése (`kubectl top`) | Tesztelve |
| 7 | Terhelés növelése | Tesztelve |
| 8 | HPA felfelé skálázás (max. 5 pod) | Tesztelve |
| 9 | Terhelés csökkentése, visszaállás 2 podra | Tesztelve |
| 10 | Python pod törlése és újraindulása | Tesztelve |
| 11 | Nginx pod törlése és újraindulása | Tesztelve |
| 12 | ConfigMap módosítás | Tesztelve |
| 13 | Python image frissítése (rolling update) | Tesztelve |
| 14 | Telepítés Helmmel (`./deploy.sh`) | Tesztelve |
| 15 | Frissítés Helmmel (`values.yaml` + `./deploy.sh`) | Tesztelve |
| 16 | Eltávolítás Helmmel (`helm uninstall`) | Tesztelve |
