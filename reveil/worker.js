// Réveil de Cogita! : Cloudflare Worker (gratuit) qui ne dépend pas du cron GitHub.
// Toutes les 30 min entre 1h et 8h (heure de Paris) :
//  - si le site du jour n'est pas encore construit et qu'aucune collecte ne tourne, lance la collecte (workflow_dispatch) ;
//  - à partir de 6h45, si le site n'est toujours pas construit, ouvre une alerte (issue GitHub = mail) et, si configuré, Telegram.
// Secrets : GITHUB_TOKEN (jeton fin, dépôt cogita, Actions + Issues en écriture) ; optionnel TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID.

const REPO = "fosho1024/cogita";
const WF = "nuit.yml";
const MAX_LANCEMENTS = 3; // par nuit, pour ne pas boucler si la collecte plante

export function heureParis(d = new Date()) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
      .formatToParts(d).map((x) => [x.type, x.value]));
  return { jour: `${p.year}-${p.month}-${p.day}`, minutes: Number(p.hour) * 60 + Number(p.minute) };
}

// Ce qu'il faut faire, sans effet de bord (testé à part).
export function decider({ minutes, siteDuJour, enCours, lancementsDuJour, alerteDejaOuverte }) {
  if (siteDuJour) return "rien";
  if (minutes < 60 || minutes >= 8 * 60) return "rien";
  if (minutes >= 6 * 60 + 45) return alerteDejaOuverte ? "rien" : "alerte";
  if (enCours) return "rien";
  if (lancementsDuJour >= MAX_LANCEMENTS) return "rien";
  return "lancer";
}

async function gh(env, chemin, init = {}) {
  const r = await fetch(`https://api.github.com${chemin}`, {
    ...init,
    headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "cogita-reveil", ...(init.headers || {}) },
  });
  if (!r.ok && r.status !== 204) throw new Error(`GitHub ${chemin} : ${r.status} ${await r.text()}`);
  return r.status === 204 ? null : r.json();
}

async function etat(env, jour) {
  const site = await gh(env, `/repos/${REPO}/commits/site`);
  const runs = (await gh(env, `/repos/${REPO}/actions/workflows/${WF}/runs?per_page=20`)).workflow_runs;
  const debutJour = Date.parse(`${jour}T00:00:00+01:00`) - 3600e3; // large : couvre l'heure d'été
  const issues = await gh(env, `/repos/${REPO}/issues?state=open&labels=alerte&per_page=20`);
  return {
    siteDuJour: site.commit.message.trim() === `Site du ${jour}`,
    enCours: runs.some((r) => r.status !== "completed"),
    lancementsDuJour: runs.filter((r) => Date.parse(r.created_at) >= debutJour).length,
    alerteDejaOuverte: issues.some((i) => i.title.includes(jour)),
    dernierRun: runs[0] ? `${runs[0].event} ${runs[0].status}/${runs[0].conclusion} ${runs[0].created_at} ${runs[0].html_url}` : "aucun",
    dernierSite: `${site.commit.message} (${site.commit.committer.date})`,
  };
}

async function telegram(env, texte) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) return;
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text: texte, disable_web_page_preview: true }),
  });
}

export async function tour(env, maintenant = new Date()) {
  const { jour, minutes } = heureParis(maintenant);
  const e = await etat(env, jour);
  const action = decider({ minutes, ...e });
  if (action === "lancer") {
    await gh(env, `/repos/${REPO}/actions/workflows/${WF}/dispatches`, { method: "POST", body: JSON.stringify({ ref: "main" }) });
  } else if (action === "alerte") {
    const corps = `Le site joincogita.com n'est pas reconstruit ce matin (${jour}, 6h45 Paris).\n\n- Dernier site : ${e.dernierSite}\n- Dernière collecte : ${e.dernierRun}\n- Lancements cette nuit : ${e.lancementsDuJour}\n\nRelancer : Actions > Collecte de nuit > Run workflow, ou \`gh workflow run nuit.yml -R ${REPO}\`.`;
    await gh(env, `/repos/${REPO}/issues`, { method: "POST", body: JSON.stringify({ title: `Alerte : site pas reconstruit le ${jour}`, body: corps, labels: ["alerte"] }) });
    await telegram(env, `Cogita! : site pas reconstruit ce matin (${jour}). Dernière collecte : ${e.dernierRun}`);
  }
  console.log(JSON.stringify({ jour, minutes, action, ...e }));
  return { jour, minutes, action, ...e };
}

export default {
  async scheduled(_event, env, ctx) {
    ctx.waitUntil(tour(env));
  },
};
