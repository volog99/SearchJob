import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts"

import type { TrendDay } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import { formatDayMonth } from "@/lib/dates"

const config = {
  jobs: { label: "Annunci rilevati", color: "var(--chart-2)" },
  pertinent: { label: "Pertinenti", color: "var(--chart-1)" },
  applications: { label: "Candidature", color: "var(--chart-3)" },
} satisfies ChartConfig

/** Andamento giornaliero di annunci rilevati, pertinenti e candidature. */
export default function Trend({ days }: { days: TrendDay[] }) {
  const data = days.map((d) => ({ ...d, label: formatDayMonth(String(d.day)) }))
  return (
    <Card>
      <CardHeader>
        <CardTitle>Andamento</CardTitle>
      </CardHeader>
      <CardContent>
        <ChartContainer
          config={config}
          className="h-56 w-full"
          data-testid="andamento"
        >
          <LineChart data={data} margin={{ left: 0, right: 8 }}>
            <CartesianGrid vertical={false} />
            <XAxis
              dataKey="label"
              tickLine={false}
              axisLine={false}
              minTickGap={24}
            />
            <YAxis
              allowDecimals={false}
              tickLine={false}
              axisLine={false}
              width={28}
            />
            <ChartTooltip content={<ChartTooltipContent />} />
            <ChartLegend content={<ChartLegendContent />} />
            <Line
              dataKey="jobs"
              stroke="var(--color-jobs)"
              dot={false}
              strokeWidth={2}
            />
            <Line
              dataKey="pertinent"
              stroke="var(--color-pertinent)"
              dot={false}
              strokeWidth={2}
            />
            <Line
              dataKey="applications"
              stroke="var(--color-applications)"
              dot={false}
              strokeWidth={2}
              strokeDasharray="4 3"
            />
          </LineChart>
        </ChartContainer>
      </CardContent>
    </Card>
  )
}
