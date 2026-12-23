import * as ToggleGroup from "@radix-ui/react-toggle-group"

export function Choice<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: readonly T[]
  value: T
  onChange: (value: T) => void
}) {
  return (
    <ToggleGroup.Root
      className="choice"
      aria-label={label}
      type="single"
      value={value}
      onValueChange={(next) => {
        const match = options.find((option) => option === next)
        if (match) onChange(match)
      }}
    >
      {options.map((option) => (
        <ToggleGroup.Item key={option} value={option}>
          {option}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  )
}
