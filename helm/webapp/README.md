# Webapp Helm Chart

Ez a Helm chart telepíti a kétszintű Nginx + Python webalkalmazást, a load generator-t és a HPA-t egy k8s klaszterbe.

## Telepített erőforrások

- `python-backend` Deployment és Service
- `python-hpa` Horizontal Pod Autoscaler
- `nginx-frontend` Deployment, Service és `nginx-config` ConfigMap
- `python-load-generator` Deployment és `load-generator-config` ConfigMap

## Főbb konfigurációs paraméterek (`values.yaml`)

| Paraméter | Alapérték | Leírás |
|---|---|---|
| `python.image.repository` | `sreterakos/python-app` | A backend és a load generator közös Python image neve |
| `python.image.tag` | `"2.0"` | A Python image verziója (tag) |
| `python.replicas` | `2` | Backend kezdeti replikaszáma |
| `python.service.port` | `8080` | A belső backend ClusterIP Service portja |
| `python.resources` | `100m/500m`, `128Mi/256Mi` | Backend CPU/memória request és limit |
| `hpa.minReplicas` / `maxReplicas` | `2` / `5` | HPA minimális és maximális replikaszám |
| `hpa.targetCPUUtilizationPercentage` | `50` | Cél átlagos CPU-kihasználtság (%) |
| `nginx.replicas` | `1` | Nginx replikaszám |
| `nginx.service.nodePort` | `31847` | Külső eléréshez használt NodePort |
| `nginx.resources` | `50m/250m`, `64Mi/128Mi` | Nginx CPU/memória request és limit |
| `loadGenerator.replicas` | `1` | Load generator replikaszám |
| `loadGenerator.resources` | `50m/200m`, `64Mi/128Mi` | Load generator CPU/memória request és limit |
| `loadGenerator.config.requestInterval` | `1` | Várakozási idő a kéréscsomagok között (mp) |
| `loadGenerator.config.computeDuration` | `5` | Egy számítási kérés időtartama (mp) |
| `loadGenerator.config.concurrentRequests` | `3` | Egyszerre indított párhuzamos kérések száma |

## Használat

Ellenőrzése:
```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace i0orq8
```

Telepítés vagy frissítés:
```bash
helm upgrade --install webapp ./helm/webapp \
  --namespace i0orq8 \
  --create-namespace
```

Állapot lekérdezése és eltávolítás:
```bash
helm status webapp -n i0orq8
helm get values webapp -n i0orq8
helm uninstall webapp -n i0orq8
```
