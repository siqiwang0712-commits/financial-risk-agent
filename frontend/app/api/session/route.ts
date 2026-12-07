import { NextRequest, NextResponse } from "next/server";
import {
  session,
  login,
  lifetime,
  privateOrigin,
  cookieName,
  sameOrigin,
} from "../../../lib/session";
function change(request: NextRequest) {
  if (!sameOrigin(request)) return new NextResponse(null, { status: 403 });
  const clear = request.method === "DELETE";
  const token = clear ? "" : login(request.headers.get("x-workspace-login") || "");
  if (!clear && !token) return new NextResponse(null, { status: 401 });
  const response = new NextResponse(null, {
    status: 204,
    headers: { "Cache-Control": "no-store" },
  });
  response.cookies.set(cookieName, token || "", {
    httpOnly: true,
    secure: privateOrigin()?.protocol === "https:",
    sameSite: "strict",
    path: "/api",
    maxAge: clear ? 0 : lifetime,
  });
  return response;
}
export { change as POST, change as DELETE };

export function GET(request: NextRequest) {
  return NextResponse.json(
    { active: !!session(request, "workspace") },
    { headers: { "Cache-Control": "private, no-store" } },
  );
}
