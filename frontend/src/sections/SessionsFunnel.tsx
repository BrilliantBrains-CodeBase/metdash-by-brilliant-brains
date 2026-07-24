import {
  useMetric,
  type Period,
  type Funnel,
  type Sessions,
} from "../lib/api";
import { formatNum } from "../lib/format";
import { SectionBlock } from "../components/ui/SectionBlock";
import { Card, CardTitle } from "../components/ui/Card";
import { FunnelChart } from "../components/ui/FunnelChart";
import { HbarList } from "../components/ui/HbarList";

function SessionsCard({
  title,
  by,
  period,
  color,
}: {
  title: string;
  by: string;
  period: Period;
  color: string;
}) {
  const { data } = useMetric<Sessions>(
    `/metrics/sessions?by=${by}`,
    period,
  );
  return (
    <Card>
      <CardTitle>{title}</CardTitle>
      {data?.available ? (
        <HbarList
          items={data.rows
            .slice(0, 6)
            .map((r) => ({ label: r.name, value: r.value }))}
          format={formatNum}
          color={color}
        />
      ) : (
        <p className="py-4 text-sm text-muted">
          Sessions data not connected yet (comes from the analytics sync).
        </p>
      )}
    </Card>
  );
}

export function SessionsFunnel({ period }: { period: Period }) {
  const funnel = useMetric<Funnel>("/metrics/funnel", period);
  return (
    <SectionBlock
      title="Sessions &amp; Funnel"
      description="Storefront traffic funnel and session breakdowns from the analytics sync."
    >
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>
            Conversion Rate Breakdown
            {funnel.data?.available && (
              <span className="ml-2 text-teal">
                {funnel.data.conversion_rate.toFixed(2)}%
              </span>
            )}
          </CardTitle>
          {funnel.data?.available ? (
            <FunnelChart stages={funnel.data.stages} />
          ) : (
            <p className="py-4 text-sm text-muted">
              Funnel data not connected yet.
            </p>
          )}
        </Card>
        <SessionsCard
          title="Sessions by Location"
          by="location"
          period={period}
          color="var(--color-c1)"
        />
      </div>
      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <SessionsCard
          title="Sessions by Social Referrer"
          by="referrer"
          period={period}
          color="var(--color-violet)"
        />
        <SessionsCard
          title="Sessions by Landing Page"
          by="landing_page"
          period={period}
          color="var(--color-c4)"
        />
      </div>
    </SectionBlock>
  );
}
