import './styles.css';
import './lab.css';
const title='FinRisk · Evidence-Constrained Decision Intelligence';
const description='Explore how shared sources, evidence costs and selective risk affect financial decisions. Interactive research tools and replayable SEC filing examples.';
export const metadata={title,description,openGraph:{title,description,type:'website'}};
export default function Layout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>}
