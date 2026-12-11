"use client";

import { useMemo, useState } from "react";

type Application = { id: string; company: string; title: string; category: string; createdAt: string; date: string; score: number | null; location: string | null; hasCoverLetter: boolean; artifactCount: number };
const categories = ["All", "AI / ML", "Software Engineering", "Forward Deployed", "Systems / Infra", "Data"];
const labels: Record<string, string> = { All: "全部", "AI / ML": "AI / ML", "Software Engineering": "软件工程", "Forward Deployed": "Forward Deployed", "Systems / Infra": "系统 / 基础设施", Data: "数据" };
const shortDate = (iso: string) => new Intl.DateTimeFormat("zh-CN", { month: "short", day: "numeric", timeZone: "America/Detroit" }).format(new Date(iso));
const fullDate = (iso: string) => new Intl.DateTimeFormat("zh-CN", { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "America/Detroit" }).format(new Date(iso));

export default function Dashboard({ applications }: { applications: Application[] }) {
  const [category, setCategory] = useState("All");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<"newest" | "oldest" | "score">("newest");
  const [visible, setVisible] = useState(12);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return applications.filter((app) => category === "All" || app.category === category)
      .filter((app) => !q || `${app.company} ${app.title} ${app.location || ""}`.toLowerCase().includes(q))
      .sort((a, b) => sort === "oldest" ? a.createdAt.localeCompare(b.createdAt) : sort === "score" ? (b.score ?? -1) - (a.score ?? -1) : b.createdAt.localeCompare(a.createdAt));
  }, [applications, category, query, sort]);

  const byDay = useMemo(() => {
    const counts = new Map<string, number>();
    applications.forEach((app) => counts.set(app.date, (counts.get(app.date) || 0) + 1));
    return [...counts].sort(([a], [b]) => a.localeCompare(b));
  }, [applications]);
  const maxDay = Math.max(...byDay.map(([, count]) => count));
  const byCategory = useMemo(() => categories.slice(1).map((name) => ({ name, count: applications.filter((app) => app.category === name).length })).filter((item) => item.count).sort((a, b) => b.count - a.count), [applications]);
  const uniqueCompanies = new Set(applications.map((app) => app.company)).size;
  const activeDays = new Set(applications.map((app) => app.date)).size;
  const scored = applications.filter((app) => app.score !== null);
  const avgScore = Math.round(scored.reduce((sum, app) => sum + (app.score || 0), 0) / scored.length);
  const busiest = byDay.reduce((best, current) => current[1] > best[1] ? current : best, byDay[0]);

  const chooseCategory = (value: string) => { setCategory(value); setVisible(12); };

  return <main>
    <header className="topbar">
      <a className="brand" href="#top" aria-label="申请雷达首页"><span>XC</span> APPLICATION RADAR</a>
      <div className="status"><i /> 数据更新至 {shortDate(applications[0].createdAt)}</div>
    </header>

    <section className="hero" id="top">
      <div><p className="eyebrow">2027 NEW GRAD · APPLICATION INTELLIGENCE</p><h1>我的申请，<br /><em>一目了然。</em></h1><p className="intro">把散落在文件夹里的申请记录，变成可复盘的求职节奏。时间来自每个申请目录首个对外产物的创建时间。</p></div>
      <div className="hero-number"><strong>{applications.length}</strong><span>份定制申请</span><small>{shortDate(applications.at(-1)!.createdAt)} — {shortDate(applications[0].createdAt)}</small></div>
    </section>

    <section className="metrics" aria-label="申请概览">
      <article><span>公司覆盖</span><strong>{uniqueCompanies}</strong><small>家公司</small></article>
      <article><span>活跃天数</span><strong>{activeDays}</strong><small>天有产出</small></article>
      <article><span>平均 ATS</span><strong>{avgScore}</strong><small>/ 100</small></article>
      <article><span>最高产日</span><strong>{busiest[1]}</strong><small>{shortDate(`${busiest[0]}T12:00:00Z`)}</small></article>
    </section>

    <section className="analytics">
      <article className="panel timeline-panel">
        <div className="panel-head"><div><p className="kicker">PACE</p><h2>申请节奏</h2></div><span>按生成日期</span></div>
        <div className="timeline" aria-label="每日申请数量柱状图">{byDay.map(([date, count], index) => <div className="day" key={date} title={`${date}: ${count} 份`}><b>{count}</b><div className="bar-track"><div className="bar" style={{ height: `${Math.max(8, count / maxDay * 100)}%` }} /></div><span>{index % 3 === 0 || index === byDay.length - 1 ? date.slice(5).replace("-", "/") : ""}</span></div>)}</div>
      </article>
      <article className="panel mix-panel">
        <div className="panel-head"><div><p className="kicker">ROLE MIX</p><h2>岗位方向</h2></div></div>
        <div className="mix-list">{byCategory.map((item, index) => <button key={item.name} onClick={() => chooseCategory(item.name)}><span className={`dot dot-${index}`} /><label>{labels[item.name]}</label><div><i style={{ width: `${item.count / applications.length * 100}%` }} /></div><strong>{item.count}</strong><small>{Math.round(item.count / applications.length * 100)}%</small></button>)}</div>
      </article>
    </section>

    <section className="records">
      <div className="records-heading">
        <div><p className="kicker">APPLICATION LOG</p><h2>申请明细 <span>{filtered.length}</span></h2></div>
        <div className="controls"><label className="search"><span>⌕</span><input value={query} onChange={(e) => { setQuery(e.target.value); setVisible(12); }} placeholder="搜索公司、岗位或地点" aria-label="搜索申请" /></label><select value={sort} onChange={(e) => setSort(e.target.value as typeof sort)} aria-label="排序方式"><option value="newest">最新优先</option><option value="oldest">最早优先</option><option value="score">ATS 分数</option></select></div>
      </div>
      <div className="filters" role="group" aria-label="岗位类别">{categories.map((item) => <button className={category === item ? "active" : ""} key={item} onClick={() => chooseCategory(item)}>{labels[item]}</button>)}</div>
      <div className="table-wrap"><table><thead><tr><th>日期</th><th>公司 / 岗位</th><th>方向</th><th>地点</th><th>ATS</th></tr></thead><tbody>{filtered.slice(0, visible).map((app) => <tr key={app.id}><td><time dateTime={app.createdAt}>{fullDate(app.createdAt)}</time></td><td><strong>{app.company}</strong><span>{app.title}</span></td><td><b className="tag">{labels[app.category]}</b></td><td>{app.location || "—"}</td><td>{app.score !== null ? <span className={`score ${app.score >= 80 ? "high" : ""}`}>{Math.round(app.score)}</span> : "—"}</td></tr>)}</tbody></table>{!filtered.length && <div className="empty">没有找到匹配的申请记录。</div>}</div>
      {visible < filtered.length && <button className="load-more" onClick={() => setVisible((value) => value + 12)}>加载更多 <span>↓</span></button>}
    </section>
    <footer><span>APPLICATION RADAR</span><p>基于本地 applications 目录生成 · America/Detroit</p></footer>
  </main>;
}
