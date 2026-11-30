# O domínio é registrado no Cloudflare, que guarda o DNS: os registros vão para a
# zona que já existe, como nos outros sites. Só DNS (sem proxy): o CloudFront já
# termina o TLS com o certificado do ACM.
data "cloudflare_zone" "site" {
  filter = {
    name = join(".", slice(split(".", var.domain_name), 1, length(split(".", var.domain_name))))
  }
}

resource "aws_acm_certificate" "site" {
  domain_name       = var.domain_name
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "cloudflare_dns_record" "cert_validation" {
  for_each = {
    for o in aws_acm_certificate.site.domain_validation_options : o.domain_name => {
      name   = trimsuffix(o.resource_record_name, ".")
      type   = o.resource_record_type
      record = trimsuffix(o.resource_record_value, ".")
    }
  }

  zone_id = data.cloudflare_zone.site.zone_id
  name    = each.value.name
  type    = each.value.type
  content = each.value.record
  ttl     = 300
  proxied = false
}

resource "aws_acm_certificate_validation" "site" {
  certificate_arn         = aws_acm_certificate.site.arn
  validation_record_fqdns = [for r in cloudflare_dns_record.cert_validation : r.name]
}

resource "cloudflare_dns_record" "site" {
  zone_id = data.cloudflare_zone.site.zone_id
  name    = var.domain_name
  type    = "CNAME"
  content = aws_cloudfront_distribution.site.domain_name
  ttl     = 1 # automático
  proxied = false
}
