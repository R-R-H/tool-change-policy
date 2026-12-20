// Run the web checker's engine on every sample and write outputs/engine_results.csv.
// Usage: node gcode_checker/run_engine.js   (run python gcode_checker/fetch_samples.py first)
const fs = require("fs"), path = require("path");
const g = require(path.join(__dirname, "..", "docs", "gcode-checker", "engine.js"));
const dirs = [path.join(__dirname, "samples"), path.join(__dirname, "samples", "public")];
const rows = ["file,tool,feed_min,feed_len_mm,feed_moves,feed_mm_per_rev,warnings"];
const notes = [];
for (const d of dirs) {
  if (!fs.existsSync(d)) continue;
  for (const f of fs.readdirSync(d).sort()) {
    const p = path.join(d, f);
    if (!fs.statSync(p).isFile() || (d === dirs[0] && !f.endsWith(".nc"))) continue;
    const r = g.analyze(fs.readFileSync(p, "utf8"));
    for (const t of r.tools) rows.push([f, t.tool, t.feedMin, t.feedLenMm, t.nFeed, t.feedPerRev ?? "", r.warnings.map(w => w.key).join(" ")].join(","));
    notes.push(`${f}: ${r.lines} lines, ${r.tools.length} tools, ${r.feedLines} feed moves, ${r.rapidLines} rapids; warnings: ${r.warnings.map(w => `${w.key} (x${w.count}, first at line ${w.line})`).join("; ") || "none"}`);
  }
}
fs.mkdirSync(path.join(__dirname, "outputs"), { recursive: true });
fs.writeFileSync(path.join(__dirname, "outputs", "engine_results.csv"), rows.join("\n") + "\n");
fs.writeFileSync(path.join(__dirname, "outputs", "engine_warnings.txt"), notes.join("\n") + "\n");
console.log(rows.join("\n")); console.log(notes.join("\n"));
