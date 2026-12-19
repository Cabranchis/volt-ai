import { unstable_rethrow } from "next/navigation";
import type { NextRequest } from "next/server";
import { createMemoryLimiter } from "@/lib/ai/ratelimit";
import { FIXED_ENDPOINT_LIMIT, jsonResponse, limitClient } from "@/lib/api";
import { getHealth, getTrackRecord } from "@/lib/data";
import { assessHealth, failureReason, type HealthAssessment } from "@/lib/health";
import { assessLiveRecord } from "@/lib/live-watch";

/**
 * A monitor asks every few minutes, and a database that is asked that often never goes to sleep:
 * it spends its monthly compute allowance and then refuses every connection. So the CDN answers for
 * half an hour, and the limiter counts in memory instead of writing a row per request.
 */
const CACHE_SECONDS = 1800;
/** Shorter when the database does not answer, so a recovery shows soon. */
const UNREACHABLE_CACHE_SECONDS = 300;

const limiter = createMemoryLimiter();

function healthResponse(body: unknown, seconds: number): Response {
  const response = jsonResponse(body);
  response.headers.set("Cache-Control", `public, s-maxage=${seconds}`);
  return response;
}

/** The same keys as a normal answer, with nothing to report but the outage. */
function unreachable(): Response {
  const assessment: HealthAssessment = {
    status: "degraded",
    reasons: ["database_unreachable"],
    ages: { dataDays: null, modelDays: null, forecastDays: null },
  };
  return healthResponse(
    {
      ...assessment,
      liveRecord: null,
      source: "postgres",
      generatedAt: new Date().toISOString(),
      series: [],
      model: { trainedAt: null },
      forecast: { issuedAt: null },
      datasets: [],
    },
    UNREACHABLE_CACHE_SECONDS,
  );
}

/**
 * The live record is advice. A failure reading it must not take the health answer down with it,
 * because an outside monitor reads this endpoint: it becomes `null`, which the watchdog treats as
 * unknown.
 */
async function readLiveRecord() {
  try {
    const [demand, price] = await Promise.all([getTrackRecord("demand_kwh"), getTrackRecord("price_mean_cop_kwh")]);
    return { demand: assessLiveRecord(demand), price: assessLiveRecord(price) };
  } catch {
    return null;
  }
}

/**
 * Freshness per dataset and per series, and whether the platform is `ok`, `stale` (nothing failed
 * but the data or the forecast is older than the pipeline leaves it) or `degraded` (something is
 * broken now). The answer is always HTTP 200, also when the database does not answer: a monitor reads
 * the `status` word. Failure texts from
 * the pipeline are reduced to a reason code; they are not published.
 *
 * `liveRecord` says whether the band of each forecast covers what happened over the 28 days ending
 * on the last settled day (`verdict`: `ok`, `low` or `insufficient`), or `null` when it could not be read. It is advice
 * for the watchdog and does not change `status`.
 */
export async function GET(request: NextRequest) {
  const limited = await limitClient(request, "health", FIXED_ENDPOINT_LIMIT, limiter);
  if (limited) return limited;
  let health;
  try {
    health = await getHealth();
  } catch (error) {
    // Next's own control-flow errors are not an outage.
    unstable_rethrow(error);
    console.error("health: the database did not answer", error);
    return unreachable();
  }
  const liveRecord = await readLiveRecord();
  const assessment = assessHealth(health);
  const { datasets, ...rest } = health;
  return healthResponse(
    {
      status: assessment.status,
      reasons: assessment.reasons,
      ages: assessment.ages,
      liveRecord,
      ...rest,
      datasets: datasets.map(({ detail, ...d }) => ({
        ...d,
        reason: d.status === "error" ? failureReason(detail) : null,
      })),
    },
    CACHE_SECONDS,
  );
}
