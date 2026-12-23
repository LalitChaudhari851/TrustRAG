import { useState } from "react"
import { BarChart, Bar, CartesianGrid, XAxis, YAxis, ResponsiveContainer } from "recharts"
import { Check, RotateCcw } from "lucide-react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { z } from "zod"
import { Button } from "@/components/ui/button"
import { chatRequest } from "@/api/contracts"
import { methodCounts } from "@/api/method-counts"

const sample = chatRequest.pick({ q: true })
function InputExample() {
  const [count, setCount] = useState<number>()
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<z.input<typeof sample>>({ resolver: zodResolver(sample) })
  return (
    <form
      className="space-y-4"
      onSubmit={handleSubmit(({ q }) => setCount(Array.from(q).length))}
      onChange={() => setCount(undefined)}
    >
      <label className="block font-medium" htmlFor="sample-input">
        Question field
      </label>
      <textarea
        id="sample-input"
        className="w-full min-h-24 rounded-lg border border-border bg-background p-3 text-base"
        placeholder="Enter sample text"
        aria-invalid={!!errors.q}
        aria-describedby="sample-help"
        {...register("q")}
      />
      <p className="text-sm text-muted-foreground" id="sample-help" aria-live="polite">
        {errors.q
          ? "Enter between 1 and 8,000 characters."
          : count !== undefined
            ? "Valid length · " + count + " characters"
            : "Checks the input length locally. Text stays in this tab."}
      </p>
      <div className="flex gap-2">
        <Button type="submit">
          <Check aria-hidden />
          Validate
        </Button>
        <Button
          variant="outline"
          onClick={() => {
            reset()
            setCount(undefined)
          }}
        >
          <RotateCcw aria-hidden />
          Clear
        </Button>
      </div>
    </form>
  )
}

export function Component() {
  return (
    <>
      <div className="page-title">
        <div>
          <h1>Components</h1>
          <p>Interface samples using your current appearance settings.</p>
        </div>
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        <section className="sample">
          <h2 className="section-title">Form controls</h2>
          <InputExample />
        </section>
        <section className="sample">
          <h2 className="section-title">Bar chart</h2>
          <p className="font-medium">API operations by method</p>
          <p className="mt-1 mb-4 text-sm text-muted-foreground">Source · Local OpenAPI snapshot</p>
          <div aria-hidden="true" className="h-32">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={methodCounts} margin={{ top: 5, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--border)" />
                <XAxis
                  dataKey="method"
                  tick={{ fontSize: 12, fill: "var(--muted-foreground)" }}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis
                  width={26}
                  tick={{ fontSize: 12, fill: "var(--muted-foreground)" }}
                  allowDecimals={false}
                  tickLine={false}
                  axisLine={false}
                />
                <Bar
                  dataKey="count"
                  fill="var(--primary)"
                  barSize={36}
                  radius={[5, 5, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <dl className="mt-5 flex flex-wrap gap-5 text-sm">
            {methodCounts.map(({ method, count }) => (
              <div className="flex gap-2" key={method}>
                <dt className="font-mono text-muted-foreground">{method}</dt>
                <dd>{count}</dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
      <section className="sample mt-6">
        <h2 className="section-title">Typography</h2>
        <div className="reading">
          <h3>Document intelligence</h3>
          <p>
            Reading text uses Geist. Technical values like{" "}
            <code className="font-mono text-primary">retrieval_mode</code> use Geist Mono.
          </p>
        </div>
      </section>
    </>
  )
}
