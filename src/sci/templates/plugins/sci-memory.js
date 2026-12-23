import { readdir, stat } from "node:fs/promises"
import { join } from "node:path"

// Only inspect timestamps of small project trees. Never scan data or session transcripts.
async function newer(directory, suffix, since) {
  const entries = await readdir(directory, { withFileTypes: true })
  for (const item of entries) {
    if (item.name.startsWith(".") || item.name === "__pycache__") continue
    const path = join(directory, item.name)
    if (item.isDirectory() && await newer(path, suffix, since)) return true
    if (item.isFile() && item.name.endsWith(suffix) && (await stat(path)).mtimeMs > since) return true
  }
  return false
}

export default {
  id: "sci-memory",
  async setup(ctx) {
    const root = ctx.location.project.directory
    const hook = await ctx.session.hook("context", async (event) => {
      try {
        const since = (await stat(join(root, ".research/status.md"))).mtimeMs
        for (const [dir, suffix] of [["notebooks", ".ipynb"], ["src", ".py"], [".research", "history.md"], ["jobs", ".yaml"]]) {
          if (await newer(join(root, dir), suffix, since)) {
            event.system.push({ type: "text", text:
              "Research artifacts changed since .research/status.md. At the next milestone, use sci-memory to review and refresh relevant notes before finishing. Respect read-only requests." })
            return
          }
        }
      } catch {
        // A missing or changing workspace must never interrupt a model request.
      }
    })
    return () => hook.dispose()
  },
}
