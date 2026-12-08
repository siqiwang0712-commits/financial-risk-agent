import { Personal } from "../../components/Personal";
export const metadata = { title: "Settings", robots: { index: false } };
export default function Page() {
  return <Personal page="settings" />;
}
