import { Online } from "../components/Online";
import { LegacyLinks } from "../components/LegacyLinks";
import apple from "../public/examples/apple.json";

// Send only the featured numbers. The complete archive loads on request.
const featured = {
  date: apple.filing.period,
  assets: apple.inputs.current.current_assets,
  liabilities: apple.inputs.current.current_liabilities,
};
export default function Home() {
  return (
    <>
      <LegacyLinks />
      <Online featured={featured} />
    </>
  );
}
