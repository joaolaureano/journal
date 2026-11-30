variable "name" {
  description = "Prefixo dos recursos (bucket, função, agendamento)."
  type        = string
  default     = "journal"
}

variable "region" {
  description = "Região da AWS."
  type        = string
  default     = "us-east-1"
}

variable "domain_name" {
  description = "Endereço do jornal; a zona (o domínio sem o primeiro rótulo) fica no Cloudflare."
  type        = string
  default     = "journal.joaolaureano.dev"
}

variable "schedule_expression" {
  description = "Quando gerar a edição (sintaxe do EventBridge Scheduler)."
  type        = string
  default     = "cron(0 8 ? * MON-SAT *)" # domingo não tem edição
}

variable "collect_schedule_expression" {
  description = "Quando coletar os feeds para o pool (sintaxe do EventBridge Scheduler)."
  type        = string
  default     = "cron(55 * * * ? *)" # minuto 55: a edição das 08:00 vê o pool de 5 min antes; a coleta leva ~3 s
}

variable "schedule_timezone" {
  description = "Fuso do agendamento; deve bater com o timezone do journal.toml."
  type        = string
  default     = "America/Sao_Paulo"
}

variable "log_retention_days" {
  description = "Por quantos dias guardar os logs da Lambda."
  type        = number
  default     = 14
}

variable "permissions_boundary" {
  description = "ARN de um permissions boundary para os papéis criados (opcional)."
  type        = string
  default     = null
}

variable "github_subject_prefix" {
  description = "Prefixo do sub do token OIDC do repositório que publica pelo CI, como repo:dono/journal ou o formato com IDs. Sem ele, não há papel de CI."
  type        = string
  default     = null
}
