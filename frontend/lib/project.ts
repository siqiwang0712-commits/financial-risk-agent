import manifest from "../package.json";

export const release = "v" + manifest.version;
export const origin = "https://financial-risk-agent.vercel.app";
export const repository = "https://github.com/siqiwang0712-commits/financial-risk-agent";
export const branch = release;
export const code = repository + "/tree/" + branch;
export const source = repository + "/blob/" + branch + "/";
export const routes = {
  "/": "Overview",
  "/analyze": "Analyze",
  "/help": "Help",
  "/examples": "Examples",
  "/lab": "Research lab",
  "/filings": "Filing audit",
  "/workbench": "Workspace",
  "/research": "Research",
  "/benchmark": "FinRiskBench",
  "/certificates": "Certificates",
  "/developers": "Developers",
  "/status": "Project status",
};
export const setup = `git clone -b ${branch} ${repository}.git
cd financial-risk-agent
python -m pip install -c requirements.lock ".[research]"
python examples/preview.py`;
export function pageInfo(path: keyof typeof routes, description: string) {
  const title = routes[path];
  return {
    title,
    description,
    alternates: { canonical: path },
    openGraph: {
      title: title + " · FinRisk",
      description,
      url: path,
      type: "website" as const,
      images: ["/share"],
    },
  };
}
