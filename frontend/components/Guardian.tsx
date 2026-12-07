import Image from "next/image";
import guardian from "./guardian.png";

export function Guardian({ size = 36, named = false }) {
  return <Image className="guardian" src={guardian} alt={named ? "FinRisk Guardian" : ""}
    width={size} height={size} unoptimized priority={named} />;
}
