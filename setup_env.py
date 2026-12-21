#!/usr/bin/env python3
"""生成 AIHOT 的 .env（密钥从 /root/.hermes/.env 里的 DEEPSEEK_API_KEY 取），并建好数据库用户/库。"""
import os, secrets, subprocess, pathlib, re

root = pathlib.Path("/root/code/ainews")
envp = root / ".env"

# 取 DeepSeek key（不打印）
key = None
for line in pathlib.Path("/root/.hermes/.env").read_text().splitlines():
    if line.startswith("DEEPSEEK_API_KEY="):
        key = line.split("=", 1)[1].strip()
        break
assert key, "DEEPSEEK_API_KEY not found"

pgpass = secrets.token_hex(16)
db_user, db_name = "dailynews", "dailynews"
db_url = f"postgres://{db_user}:{pgpass}@127.0.0.1:5432/{db_name}"

# 建库/用户（幂等）
sql = f"""
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='{db_user}') THEN
    CREATE ROLE {db_user} LOGIN PASSWORD '{pgpass}';
  ELSE
    ALTER ROLE {db_user} WITH PASSWORD '{pgpass}';
  END IF;
END $$;
"""
subprocess.run(["su", "postgres", "-c", "psql -v ON_ERROR_STOP=1"], input=sql, text=True, check=True)
exists = subprocess.run(["su", "postgres", "-c", f"psql -tAc \"SELECT 1 FROM pg_database WHERE datname='{db_name}'\""],
                        capture_output=True, text=True).stdout.strip()
if exists != "1":
    subprocess.run(["su", "postgres", "-c", f"createdb -O {db_user} {db_name}"], check=True)

text = (root / ".env.example").read_text()
repl = {
    "SITE_URL": "http://localhost:3000",
    "SESSION_SECRET": secrets.token_hex(32),
    "IMG_PROXY_SIGN_SECRET": secrets.token_hex(32),
    "POSTGRES_PASSWORD": pgpass,
    "LLM_API_KEY": key,
    "LLM_MODEL": "deepseek-flash",
    "LLM_EXTRA_JSON": '{"thinking":{"type":"disabled"}}',
}
for k, v in repl.items():
    text = re.sub(rf"(?m)^{k}=.*$", f"{k}={v}".replace("\\", "\\\\"), text)
# 末段：非 Docker 需要 DATABASE_URL
text += f"\n# ===== 非 Docker 部署（Daily News）=====\nDATABASE_URL={db_url}\nAIHOT_DATA_DIR=/root/code/ainews/.data\n"
envp.write_text(text)
os.chmod(envp, 0o600)
print("wrote .env", envp.stat().st_size, "bytes; DATABASE_URL ok:", db_url.split("@")[1])
