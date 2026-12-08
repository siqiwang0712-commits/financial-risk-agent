import { Personal } from "../../../components/Personal";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return <Personal page="reports" id={(await params).id} />;
}
