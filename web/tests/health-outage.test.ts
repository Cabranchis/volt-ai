import { NextRequest } from "next/server";
import { describe, expect, it, vi } from "vitest";

const hit = vi.fn();

vi.mock("@/lib/data", () => ({
  getHealth: vi.fn(async () => {
    throw new Error("Your account or project has exceeded the quota");
  }),
  getTrackRecord: vi.fn(async () => []),
}));
vi.mock("@/lib/ai/ratelimit", async (original) => ({
  ...(await original<typeof import("@/lib/ai/ratelimit")>()),
  getRateLimiter: hit,
}));

const { GET } = await import("@/app/api/v1/health/route");

describe("GET /api/v1/health when the database does not answer", () => {
  it("answers 200 degraded without publishing the error, and never asks the database limiter", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const res = await GET(new NextRequest("http://localhost/api/v1/health"));
    expect(res.status).toBe(200);
    expect(res.headers.get("cache-control")).toBe("public, s-maxage=300");
    const body = await res.json();
    expect(body.status).toBe("degraded");
    expect(body.reasons).toEqual(["database_unreachable"]);
    expect(body.liveRecord).toBeNull();
    expect(JSON.stringify(body)).not.toContain("quota");
    expect(hit).not.toHaveBeenCalled();
  });
});
