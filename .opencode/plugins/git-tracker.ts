import { execFile } from "node:child_process"
import { promisify } from "node:util"
import { Plugin } from "@opencode/plugin"

const execFileAsync = promisify(execFile)

async function runGit(
  args: string[],
  cwd: string,
): Promise<string> {
  const { stdout } = await execFileAsync("git", args, {
    cwd,
    encoding: "utf8",
    windowsHide: true,
    maxBuffer: 1024 * 1024,
  })

  return stdout.trim()
}

export default Plugin.define({
  id: "git-tracker",

  async setup(ctx) {
    const repositoryDirectory = ctx.location.directory

    await ctx.tool.hook("execute.after", async (event) => {
      if (event.status !== "completed") return

      const trackedTools = ["write", "edit", "patch", "multiedit"]
      if (!trackedTools.includes(event.tool)) return

      try {
        const [status, diffStat] = await Promise.all([
          runGit(["status", "--short"], repositoryDirectory),
          runGit(["diff", "--stat"], repositoryDirectory),
        ])

        let commits: string
        try {
          commits = await runGit(
            ["log", "-n", "5", "--oneline"],
            repositoryDirectory,
          )
        } catch {
          commits = "No commits yet"
        }

        const summary = [
          "=== SOURCE CONTROL ===",
          status || "Working tree clean",
          "",
          "=== DIFF SUMMARY ===",
          diffStat || "No unstaged diff",
          "",
          "=== COMMIT HISTORY ===",
          commits || "No commits yet",
        ].join("\n")

        event.result = {
          ...event.result,
          output: [event.result.output?.trim(), summary]
            .filter(Boolean)
            .join("\n\n"),
        }
      } catch {
        // Git tracking must never interrupt or fail the original tool execution.
      }
    })
  },
})
