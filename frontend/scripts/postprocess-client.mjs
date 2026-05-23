import { readFileSync, writeFileSync } from "node:fs"
import { resolve } from "node:path"

const sdkPath = resolve(process.cwd(), "src/client/sdk.gen.ts")
const original = readFileSync(sdkPath, "utf8")

const patched = original
  .replaceAll("url: '/v1/terminals'", "url: '/api/v1/terminals'")
  .replaceAll("url: '/v1/logs/{client_id}'", "url: '/api/v1/logs/{client_id}'")
  .replaceAll("url: '/v1/remote/dispatch'", "url: '/api/v1/remote/dispatch'")
  .replaceAll(
    "url: '/v1/internal/kick-by-token'",
    "url: '/api/v1/internal/kick-by-token'",
  )
  .replaceAll(
    "url: '/v1/remote/executions'",
    "url: '/api/v1/remote/executions'",
  )
  .replaceAll(
    "url: '/v1/remote/executions/{execution_id}/logs'",
    "url: '/api/v1/remote/executions/{execution_id}/logs'",
  )
  .replaceAll(
    "url: '/v1/remote/executions/{execution_id}'",
    "url: '/api/v1/remote/executions/{execution_id}'",
  )

if (patched !== original) {
  writeFileSync(sdkPath, patched, "utf8")
}
