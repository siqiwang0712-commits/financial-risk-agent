import { Online } from "../components/Online";
import { LegacyLinks } from "../components/LegacyLinks";
import apple from "../public/examples/apple.json";

// Send only the featured numbers. The complete archive loads on request.
const featured = {
  date: apple.filing.period,
  priorDate: apple.filing.previous.period,
  ratio: apple.assessment.metrics.current_ratio.value.toFixed(2),
  growth: (
    apple.assessment.metrics.operating_cash_flow_growth.value * 100
  ).toFixed(1),
  current: apple.inputs.current.operating_cash_flow / 1e9,
  prior: apple.inputs.previous.operating_cash_flow / 1e9,
};
export default function Home() {
  return (
    <>
      <LegacyLinks />
      <Online featured={featured} />
    </>
  );
}
