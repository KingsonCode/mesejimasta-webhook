# 🧱 MesejiMasta™ Webhook — Local License & Campaign Test Guide

## 🔹 0. Overview
Hii README ni kwa developer environment (PowerShell + WSL) ili JWT, License verification, na Campaign sending ziende bila drama.  
Inaelezea:
- Public key environment setup  
- JWT token generation (Trial / ProSolo)  
- Verification  
- Campaign test (branding logic)  

---

## 🔹 1. Environment Setup (PowerShell)

### Set env vars
```powershell
$env:LICENSE_PUBLIC_KEY_B64 = 'dQfP0f+veDyfQrbJ8eEBiuou+g0nc10xcMBGOVoM4l8='
$env:PUBLIC_KEY_B64        = $env:LICENSE_PUBLIC_KEY_B64

$env:LICENSE_EXPECT_ISS = 'mesejimasta-local'
$env:LICENSE_EXPECT_AUD = 'mesejimasta-webhook'
$env:MM_DEBUG = '1'

Start server
uvicorn app.main:app --host 0.0.0.0 --port 8001

Sanity check
Invoke-RestMethod http://127.0.0.1:8001/debug/env
# Expected → has_key=True, key_len=44-90

🔹 2. Generate JWT (WSL)
python3 - <<'PY'
import jwt, time
from pathlib import Path

priv = Path('/mnt/d/PythonProjects/mesejimasta_app/services/license-server/ed25519-private.pem').read_bytes()
now  = int(time.time())

payload = {
  "aud": "mesejimasta-webhook",
  "iss": "mesejimasta-local",
  "sub": "dev-user",
  "device_id": "TEST-PC-02",
  "plan": "ProSolo",   # or "Trial"
  "iat": now,
  "exp": now + 30*24*3600
}
headers = {"alg":"EdDSA","kid":"ms-v1","typ":"JWT"}
print(jwt.encode(payload, priv, algorithm="EdDSA", headers=headers))
PY


Copy JWT → $TK kwa PowerShell.



🔹 3. Verify JWT
$TK = '<JWT_ULIYOPATA>'
Invoke-RestMethod http://127.0.0.1:8001/debug/verify -Method POST -ContentType "application/json" -Body (@{license_token=$TK} | ConvertTo-Json)
# Expected → “claims”

🔹 4. Send Campaigns
(A) Trial (branding lazima)
$body = @"
{
  "license_token": "$TK",
  "plan": "Trial",
  "branding_opt_in": true,
  "locale": "sw",
  "message_template": "Habari {{name}}! Ofa maalum: {{short_url}}",
  "audience": [
    { "phone": "+255710000001", "name": "Asha", "short_url": "https://idp.africa/promo" },
    { "phone": "+255710000002", "name": "Baba", "short_url": "https://idp.africa/promo" }
  ],
  "rate_mode": "smart"
}
"@
Invoke-RestMethod http://127.0.0.1:8001/api/campaigns/send -Method POST -ContentType "application/json" -Body $body


✅ Expected Response:

{"accepted":2,"failed":0,"brandingApplied":true,"plan":"Trial"}

(B) ProSolo (branding optional)
$body = @"
{
  "license_token": "$TK",
  "plan": "ProSolo",
  "branding_opt_in": false,
  "locale": "sw",
  "message_template": "Habari {{name}}! Ofa maalum: {{short_url}}",
  "audience": [
    { "phone": "+255710000001", "name": "Asha", "short_url": "https://idp.africa/promo" },
    { "phone": "+255710000002", "name": "Baba", "short_url": "https://idp.africa/promo" }
  ],
  "rate_mode": "smart"
}
"@
Invoke-RestMethod http://127.0.0.1:8001/api/campaigns/send -Method POST -ContentType "application/json" -Body $body


✅ Expected Response:

{"accepted":2,"failed":0,"brandingApplied":false,"plan":"ProSolo"}

🔹 5. Helper Script (Optional)

send-campaign.ps1:

param(
  [Parameter(Mandatory=$true)] [string]$Token,
  [Parameter(Mandatory=$true)] [string]$Plan,
  [switch]$Branding
)

$aud = @(
  @{ phone = "+255710000001"; name = "Asha"; short_url = "https://idp.africa/promo" },
  @{ phone = "+255710000002"; name = "Baba"; short_url = "https://idp.africa/promo" }
)

$payload = [ordered]@{
  license_token    = $Token
  plan             = $Plan
  branding_opt_in  = [bool]$Branding
  locale           = "sw"
  message_template = "Habari {{name}}! Ofa maalum: {{short_url}}"
  audience         = $aud
  rate_mode        = "smart"
}

Invoke-RestMethod http://127.0.0.1:8001/api/campaigns/send -Method POST -ContentType "application/json" -Body ($payload | ConvertTo-Json -Depth 5)


Usage:

.\send-campaign.ps1 -Token $TK -Plan ProSolo
# au Trial (branding lazima)
.\send-campaign.ps1 -Token $TK -Plan Trial -Branding

🔹 6. Troubleshooting
Tatizo	Sababu	Suluhisho
"Invalid license"	key_len ≠ 44, ISS/AUD haifanani, au token expired	hakikisha env, expiry & payload ziko sawa
"Branding required for this plan"	plan = Trial bila branding	weka "branding_opt_in": true
"Plan mismatch"	JWT plan ≠ body plan	weka zote sawa
422 JSON decode error	Comment au JSON isiyo valid	toa // comments
key_len=0	env haikukamatwa kabla ya server	weka env vars, kisha restart server