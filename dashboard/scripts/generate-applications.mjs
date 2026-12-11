import fs from "node:fs";
import path from "node:path";

const root = path.resolve(process.cwd(), "..");
const applicationsDir = path.join(root, "applications");
const jobsDir = path.join(root, "jobs");
const output = path.join(process.cwd(), "app", "applications-data.json");

const titleCase = (value) => value
  .split(/[-_]/)
  .filter(Boolean)
  .map((word) => /^(ai|ml|llm|mts|swe|fdse|mlops)$/i.test(word) ? word.toUpperCase() : word[0].toUpperCase() + word.slice(1))
  .join(" ");

function categoryFor(title) {
  const text = title.toLowerCase();
  if (/forward deployed|fdse|solutions engineer/.test(text)) return "Forward Deployed";
  if (/machine learning|\bml\b|artificial intelligence|\bai\b|research|perception|algorithm/.test(text)) return "AI / ML";
  if (/data scientist|data & ai|data engineer|analytics/.test(text)) return "Data";
  if (/infra|platform|systems|reliability|network|devops|kubernetes|compiler/.test(text)) return "Systems / Infra";
  return "Software Engineering";
}

function readJobMeta(slug) {
  const jdPath = path.join(jobsDir, slug, "jd.txt");
  if (!fs.existsSync(jdPath)) return {};
  const lines = fs.readFileSync(jdPath, "utf8").split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  if (!lines.length) return {};
  const companyLine = lines.find((line) => /^Company:\s*/i.test(line));
  if (companyLine) return { company: companyLine.replace(/^Company:\s*/i, ""), title: lines[0] };
  const dash = lines[0].split(/\s+[—–]\s+/);
  if (dash.length >= 2) return { company: dash[0], title: dash.slice(1).join(" — ") };
  if (/engineer|scientist|analyst|developer/i.test(lines[0]) && /university|labs?|technologies|systems|inc\.?/i.test(lines[1] || "")) {
    return { company: lines[1].split(/\s+[—–]\s+/)[0], title: lines[0] };
  }
  const company = lines[0].replace(/^Company:\s*/i, "");
  const skip = /^(location|job id|locations|employment type|about|role|description|summary)\b/i;
  const title = lines.slice(1, 7).find((line) => !skip.test(line) && line.length < 140);
  return { company, title };
}

const entries = fs.readdirSync(applicationsDir, { withFileTypes: true })
  .filter((entry) => entry.isDirectory())
  .map((entry) => {
    const slug = entry.name;
    const dir = path.join(applicationsDir, slug);
    const files = fs.readdirSync(dir).filter((name) => fs.statSync(path.join(dir, name)).isFile());
    const times = files.map((name) => fs.statSync(path.join(dir, name)).birthtimeMs).filter(Number.isFinite);
    const createdAt = new Date(Math.min(...times)).toISOString();
    const meta = readJobMeta(slug);
    const fallback = titleCase(slug);
    let company = meta.company || fallback.split(" ")[0];
    let title = meta.title || fallback.replace(new RegExp(`^${company.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s+`, "i"), "");
    if (/^https?:\/\//i.test(company)) company = fallback.split(" ")[0];

    let analysis = {};
    const analysisPath = path.join(dir, "_internal", "analysis.json");
    try { analysis = JSON.parse(fs.readFileSync(analysisPath, "utf8")); } catch {}
    const score = analysis?.ats?.overall_score ?? null;
    const location = analysis?.jd?.metadata?.location || null;

    return {
      id: slug,
      company,
      title,
      category: categoryFor(`${title} ${slug}`),
      createdAt,
      date: createdAt.slice(0, 10),
      score,
      location,
      hasCoverLetter: files.some((name) => /cover.?letter/i.test(name)),
      artifactCount: files.length,
    };
  })
  .sort((a, b) => b.createdAt.localeCompare(a.createdAt));

fs.writeFileSync(output, `${JSON.stringify(entries, null, 2)}\n`);
console.log(`Generated ${entries.length} application records at ${output}`);
