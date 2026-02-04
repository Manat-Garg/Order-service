{{- define "order-service.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "order-service.fullname" -}}
{{- printf "%s-%s" (include "order-service.name" .) .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
