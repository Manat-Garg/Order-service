resource "kubernetes_namespace" "orders" {
  metadata {
    name = "orders"
  }
}

resource "kubernetes_namespace" "monitoring" {
  metadata {
    name = "monitoring"
  }
}

resource "kubernetes_namespace" "logging" {
  metadata {
    name = "logging"
  }
}

# -------------------------
# PostgreSQL (Bitnami)
# -------------------------
resource "helm_release" "postgres" {
  name             = "orders-postgres"
  chart            = "oci://registry-1.docker.io/bitnamicharts/postgresql"
  version          = "18.2.3"
  namespace        = kubernetes_namespace.orders.metadata[0].name
  create_namespace = false
  wait             = true

  values = [<<EOF
auth:
  postgresPassword: postgres
  username: postgres
  password: postgres
  database: orders_db

primary:
  persistence:
    enabled: false

resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    cpu: 200m
    memory: 256Mi
EOF
  ]
}

# -------------------------
# Redis (Bitnami)
# -------------------------
resource "helm_release" "redis" {
  name             = "orders-redis"
  chart            = "oci://registry-1.docker.io/bitnamicharts/redis"
  version          = "24.1.2"
  namespace        = kubernetes_namespace.orders.metadata[0].name
  create_namespace = false
  wait             = true

  values = [<<EOF
architecture: standalone

auth:
  enabled: false

master:
  persistence:
    enabled: false

resources:
  requests:
    cpu: 50m
    memory: 64Mi
  limits:
    cpu: 100m
    memory: 128Mi
EOF
  ]
}

# -------------------------
# Kafka (Bitnami)
# -------------------------
resource "helm_release" "kafka" {
  name             = "orders-kafka"
  chart            = "oci://registry-1.docker.io/bitnamicharts/kafka"
  version          = "32.4.3"
  namespace        = kubernetes_namespace.orders.metadata[0].name
  create_namespace = false
  wait             = true

  values = [<<EOF
controller:
  replicaCount: 1
  persistence:
    enabled: false
  resources:
    requests:
      cpu: 200m
      memory: 256Mi
    limits:
      cpu: 400m
      memory: 512Mi

broker:
  replicaCount: 1
  persistence:
    enabled: false
  resources:
    requests:
      cpu: 200m
      memory: 256Mi
    limits:
      cpu: 400m
      memory: 512Mi

zookeeper:
  enabled: false

kraft:
  enabled: true

image:
  registry: docker.io
  repository: bitnamilegacy/kafka
  tag: 4.0.0-debian-12-r10
EOF
  ]
}

# -------------------------
# Observability: Prometheus + Grafana
# -------------------------
resource "helm_release" "kube_prometheus" {
  name             = "orders-monitoring"
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  namespace        = kubernetes_namespace.monitoring.metadata[0].name
  create_namespace = false
  wait             = true

  depends_on = [
    kubernetes_namespace.monitoring,
  ]

  values = [<<EOF
prometheus:
  prometheusSpec:
    serviceMonitorSelector: {}
    serviceMonitorNamespaceSelector: {}
    podMonitorSelector: {}
    podMonitorNamespaceSelector: {}

grafana:
  adminPassword: admin
  defaultDashboardsEnabled: true
  sidecar:
    dashboards:
      enabled: true
      label: grafana_dashboard
      searchNamespace: ALL
EOF
  ]
}

resource "kubernetes_config_map" "order_service_dashboard" {
  metadata {
    name      = "order-service-dashboard"
    namespace = kubernetes_namespace.monitoring.metadata[0].name
    labels = {
      grafana_dashboard = "1"
    }
  }

  data = {
    "order-service.json" = file("${path.module}/../grafana-dashboard.json")
  }

  depends_on = [helm_release.kube_prometheus]
}

# -------------------------
# Observability: Elasticsearch + Kibana
# -------------------------
resource "helm_release" "elasticsearch" {
  name             = "orders-elasticsearch"
  repository       = "https://helm.elastic.co"
  chart            = "elasticsearch"
  namespace        = kubernetes_namespace.logging.metadata[0].name
  create_namespace = false
  wait             = true

  depends_on = [
    kubernetes_namespace.logging,
  ]

  values = [<<EOF
replicas: 1
minimumMasterNodes: 1

# IMPORTANT:
# Don't disable security because your ES is already enforcing auth (401).
# Set a predefined password instead.
secret:
  enabled: true
  password: "0zChigolWxagvYAl"

resources:
  requests:
    cpu: "200m"
    memory: "512Mi"
  limits:
    cpu: "500m"
    memory: "1Gi"

persistence:
  enabled: false
EOF
  ]
}

resource "helm_release" "kibana" {
  name             = "orders-kibana"
  repository       = "https://helm.elastic.co"
  chart            = "kibana"
  namespace        = kubernetes_namespace.logging.metadata[0].name
  create_namespace = false
  cleanup_on_fail  = true
  wait             = true

  depends_on = [
    helm_release.elasticsearch,
  ]

  values = [<<EOF
replicaCount: 1

# IMPORTANT:
# Use SAN-safe host (matches ES cert): elasticsearch-master.logging.svc
elasticsearchHosts: "https://elasticsearch-master.logging.svc:9200"

# Let the Kibana chart use the secrets created by ES chart
elasticsearchCertificateSecret: elasticsearch-master-certs
elasticsearchCertificateAuthoritiesFile: ca.crt
elasticsearchCredentialSecret: elasticsearch-master-credentials

kibanaConfig:
  kibana.yml: |
    server.publicBaseUrl: "http://orders-kibana-kibana.logging.svc:5601"

    # Avoid Kibana feature degradation by setting stable encryption keys
    xpack.security.encryptionKey: "manat-orders-kibana-security-encryption-key-2026-abcdef123456"
    xpack.encryptedSavedObjects.encryptionKey: "manat-orders-kibana-savedobjects-key-2026-abcdef123456"
    xpack.reporting.encryptionKey: "manat-orders-kibana-reporting-key-2026-abcdef123456"

resources:
  requests:
    cpu: "100m"
    memory: "256Mi"
  limits:
    cpu: "300m"
    memory: "512Mi"

service:
  type: ClusterIP
EOF
  ]
}

# -------------------------
# Order service (your chart)
# -------------------------
resource "helm_release" "order_service" {
  name             = "order-service"
  chart            = "../charts/order-service"
  namespace        = kubernetes_namespace.orders.metadata[0].name
  create_namespace = false
  wait             = true

  depends_on = [
    helm_release.postgres,
    helm_release.redis,
    helm_release.kafka
  ]

  values = [<<EOF
image:
  repository: order-service
  tag: latest
  pullPolicy: IfNotPresent

service:
  type: ClusterIP
  port: 8100
EOF
  ]
}

# -------------------------
# Filebeat (Elastic)
# -------------------------
resource "helm_release" "filebeat" {
  name             = "orders-filebeat"
  repository       = "https://helm.elastic.co"
  chart            = "filebeat"
  namespace        = kubernetes_namespace.orders.metadata[0].name
  create_namespace = false
  wait             = true

  depends_on = [
    kubernetes_namespace.orders,
    helm_release.order_service,
    helm_release.elasticsearch,
    helm_release.kibana,
  ]

  values = [<<EOF
daemonset:
  enabled: true
deployment:
  enabled: false

filebeatConfig:
  filebeat.yml: |
    filebeat.inputs:
      - type: filestream
        id: order-service-json
        enabled: true
        paths:
          - /var/log/containers/order-service-*.log
        parsers:
          - ndjson:
              overwrite_keys: true
              add_error_key: true
        fields:
          service.name: order-service
          team: team2
          environment: $${ENVIRONMENT:production}
        fields_under_root: true
        processors:
          - add_kubernetes_metadata:
              matchers:
                - logs_path:
                    logs_path: /var/log/containers/
          - drop_fields:
              fields: ["log.offset"]

    logging.level: info
    logging.to_files: false
    logging.to_stderr: true

    output.elasticsearch:
      hosts: ["https://$${ELASTICSEARCH_HOSTS}"]
      username: "$${ELASTICSEARCH_USERNAME}"
      password: "$${ELASTICSEARCH_PASSWORD}"
      protocol: https
      ssl.certificate_authorities: ["/usr/share/filebeat/certs/ca.crt"]
      index: "logs-order-service-%%{+yyyy.MM.dd}"

    setup.template:
      enabled: true
      name: order-service-logs
      pattern: "logs-order-service-*"

    setup.kibana:
      host: $${KIBANA_HOST:http://orders-kibana-kibana.logging.svc:5601}

extraEnvs:
  # SAN-safe host for ES TLS cert
  - name: ELASTICSEARCH_HOSTS
    value: "elasticsearch-master.logging.svc:9200"

  # IMPORTANT: you MUST include these, otherwise you override defaults and lose auth
  - name: ELASTICSEARCH_USERNAME
    valueFrom:
      secretKeyRef:
        name: elasticsearch-master-credentials
        key: username
  - name: ELASTICSEARCH_PASSWORD
    valueFrom:
      secretKeyRef:
        name: elasticsearch-master-credentials
        key: password

  - name: KIBANA_HOST
    value: "http://orders-kibana-kibana.logging.svc:5601"
  - name: ENVIRONMENT
    value: kubernetes

podAnnotations:
  co.elastic.logs/enabled: "true"
EOF
  ]
}