param([string]$p = "")

function Build { docker build -t mesejimasta/webhook:local . --progress=plain }
function Dev   { docker compose --profile dev up -d webhook-dev }
function Prod  { docker compose --profile prod up -d webhook }
function Logs  { param($n="webhook-dev"); docker logs -f $n }
function Stop  { param($n="webhook-dev"); docker rm -f $n }
function Re    { Stop; Build; Dev }

switch ($p) {
  "build" { Build }
  "dev"   { Dev }
  "prod"  { Prod }
  "logs"  { Logs }
  "stop"  { Stop }
  "re"    { Re }
  default { "Usage: pwsh -f Makefile.ps1 [build|dev|prod|logs|stop|re]" }
}
