import { Personal } from "../../components/Personal";
export const metadata = { title: "Forgot-password", robots: { index: false } };
export default function Page() {
  return <Personal page="recover" />;
}
