
nerdctl -n k8s.io build -t order-service:latest .
nerdctl -n k8s.io images | grep order-service


kubectl -n orders delete pod -l app.kubernetes.io/name=order-service



kubectl -n orders get pods -w

kubectl -n orders logs -f deploy/order-service-order-service --all-containers=true


nerdctl -n k8s.io run --rm -it \
  --name order-service-test \
  -p 8100:8100 \
  order-service:latest




kubectl -n orders port-forward svc/order-service-order-service 8100:8100 & curl http://localhost:8100/health

Grafana: kubectl -n monitoring port-forward svc/orders-monitoring-grafana 3000:80
Prometheus: kubectl -n monitoring port-forward svc/orders-monitoring-kube-pro-prometheus 9090:9090
Kibana: kubectl -n logging port-forward svc/orders-kibana-kibana 5601:5601







./scripts/run_local.sh --skip-build





# kubectl delete configmap orders-kibana-kibana-helm-scripts -n logging
# kubectl delete serviceaccount pre-install-orders-kibana-kibana -n logging
# kubectl -n logging delete role pre-install-orders-kibana-kibana
# kubectl -n logging delete job post-delete-orders-kibana-kibana --ignore-not-found=true
# kubectl -n logging delete pod -l job-name=post-delete-orders-kibana-kibana --ignore-not-found=true


kubectl delete namespace logging