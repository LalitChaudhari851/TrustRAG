import { paths } from "../../openapi.json"
const methods = ["get", "post", "put", "patch", "delete", "options", "head", "trace"]
export const methodCounts = methods
  .map((method) => ({
    method: method.toUpperCase(),
    count: Object.values(paths).filter((path) => Object.hasOwn(path, method)).length,
  }))
  .filter((row) => row.count > 0)
