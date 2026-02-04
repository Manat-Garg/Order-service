output "namespace" {
  value = kubernetes_namespace.orders.metadata[0].name
}

output "postgres_release" {
  value = helm_release.postgres.name
}

output "redis_release" {
  value = helm_release.redis.name
}

output "kafka_release" {
  value = helm_release.kafka.name
}

output "order_service_release" {
  value = helm_release.order_service.name
}

output "filebeat_release" {
  value = helm_release.filebeat.name
}

output "monitoring_release" {
  value = helm_release.kube_prometheus.name
}

output "elasticsearch_release" {
  value = helm_release.elasticsearch.name
}

output "kibana_release" {
  value = helm_release.kibana.name
}
