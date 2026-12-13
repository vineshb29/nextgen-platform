type DomainNodeProps = {
  label: string
  x: number
  y: number
  active?: boolean
}

export function DomainNode({ label, x, y, active = false }: DomainNodeProps) {
  const fill = active ? "rgba(217,164,65,0.22)" : "rgba(36,217,255,0.12)"
  const stroke = active ? "#d9a441" : "#24d9ff"
  const text = active ? "#f8d88c" : "#d9f7ff"

  return (
    <g transform={`translate(${x} ${y})`}>
      <circle
        r={active ? 31 : 24}
        fill={fill}
        stroke={stroke}
        strokeOpacity={active ? 0.9 : 0.55}
        strokeWidth={active ? 2 : 1}
        className={active ? "motion-safe:animate-pulse" : undefined}
      />
      <circle r={active ? 8 : 5} fill={stroke} opacity={active ? 0.95 : 0.65} />
      <text
        y={active ? 49 : 40}
        textAnchor="middle"
        fill={text}
        fontSize={active ? 13 : 11}
        fontWeight={active ? 700 : 600}
      >
        {label}
      </text>
    </g>
  )
}
