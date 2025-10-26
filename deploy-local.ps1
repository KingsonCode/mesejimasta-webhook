# ====== 1) Mint JWT (Python inline kwa PowerShell) ======
# (a) andika code ya Python kama here-string
$pyCode = @'
import os, json, base64, time, sys
try:
    from nacl.signing import SigningKey
    from nacl.encoding import RawEncoder
except Exception as e:
    print("ERROR: PyNaCl missing. Install with: pip install pynacl", file=sys.stderr)
    sys.exit(2)

def b64u(s: bytes) -> str:
    return base64.urlsafe_b64encode(s).rstrip(b"=").decode()

def b64u_dec(s: str) -> bytes:
    s = s.replace("-", "+").replace("_", "/")
    s += "=" * ((4 - len(s) % 4) % 4)
    return base64.b64decode(s)

seed_b64u = os.environ.get("PRIVATE_KEY_B64URL","").strip()
if not seed_b64u:
    print("ERROR_NO_SEED", file=sys.stderr); sys.exit(3)

try:
    seed = b64u_dec(seed_b64u)
except Exception as e:
    print("ERROR_SEED_DECODE", str(e), file=sys.stderr); sys.exit(4)

if len(seed) != 32:
    print("ERROR_SEED_LEN", len(seed), file=sys.stderr); sys.exit(5)

sk = SigningKey(seed)
vk = sk.verify_key

iat = int(time.time())
exp = iat + int(os.environ.get("TTL_SECS","7200"))
hdr = {"alg":"EdDSA","kid":"ms-v1","typ":"JWT"}
claims = {
  "aud": os.environ.get("AUD","mesejimasta-webhook"),
  "device_id": os.environ.get("DEVICE_ID","TEST-PC-02"),
  "exp": exp,
  "iat": iat,
  "iss": "mesejimasta-local",
  "plan": os.environ.get("PLAN","Trial"),
  "sub": os.environ.get("SUB","dev-user"),
}
h = b64u(json.dumps(hdr, separators=(",",":")).encode())
p = b64u(json.dumps(claims, separators=(",",":")).encode())
sig = sk.sign(f"{h}.{p}".encode(), encoder=RawEncoder).signature
jwt = f"{h}.{p}.{b64u(sig)}"
print(jwt)
print("PUBKEY_STD="+base64.b64encode(bytes(vk)).decode())
'@

# (b) andika code kwenye temp file kisha i-run na python
$tmpPy = New-TemporaryFile
Set-Content -Path $tmpPy -Value $pyCode -Encoding UTF8

# env vars zinazotumiwa na Python (tayari zipo juu ya script yako)
# $env:PRIVATE_KEY_B64URL, $env:AUD, $env:DEVICE_ID, $env:SUB, $env:PLAN, $env:TTL_SECS

$mint = & python $tmpPy 2>&1
$exit = $LASTEXITCODE
Remove-Item $tmpPy -Force -ErrorAction SilentlyContinue

if ($exit -ne 0) {
  Write-Error "Python minting failed:`n$mint"
  exit 1
}

# (c) chota JWT (mstari wa kwanza) na PUBKEY_STD (mstari unaoanza na PUBKEY_STD=)
$lines = $mint -split "`r?`n"
$jwt   = $lines[0].Trim()
$pub   = ($lines | Where-Object { $_ -like 'PUBKEY_STD=*' } | Select-Object -First 1)
if ($pub) { $pub = $pub.Substring(11) }

$env:MM_TOKEN = $jwt
"Minted JWT LEN=$($env:MM_TOKEN.Length) ENDS=$($env:MM_TOKEN.Substring($env:MM_TOKEN.Length-12))"
if ($pub) { "Minted PUBKEY_STD=$pub" } 
