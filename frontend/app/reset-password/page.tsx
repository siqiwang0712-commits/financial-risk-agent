import { Personal } from "../../components/Personal";
export const metadata = { title: "Reset-password", robots: { index: false } };
export default function Page() {
  return <Personal page="recover" />;
}
