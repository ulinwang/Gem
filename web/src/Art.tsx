// Deterministic vector illustrations. These are cover art, not measured data.
import { memo } from 'react'
export const Art = memo(function Art({ type }: { type: number }) {
  let state = 29 + type
  const rnd = () => {
    state = (state * 16807) % 2147483647
    return state / 2147483647
  }
  const ink = ['#127967', '#46679a', '#b15d3e'][type]
  const nodes = Array.from({ length: 60 }, (_, i) => {
    const k = i % 4,
      [cx, cy] = [
        [53, 48],
        [133, 25],
        [214, 58],
        [302, 27],
      ][k],
      theta = rnd() * 6.28,
      r = rnd() * 51
    return { x: cx + r * Math.cos(theta), y: cy + r * Math.sin(theta) * 0.83, r: rnd() ** 3 * 4 + 1 }
  })
  return (
    <svg
      viewBox="0 0 335 90"
      preserveAspectRatio="xMidYMid slice"
      width="100%"
      height="100%"
      fill="none"
      aria-hidden
    >
      {type === 0 && (
        <>
          {nodes.map((d, i) =>
            nodes.map((e, j) =>
              i < j && Math.hypot(e.x - d.x, e.y - d.y) < 56 ? (
                <path
                  key={j}
                  d={`M${d.x} ${d.y}L${e.x} ${e.y}`}
                  stroke={ink}
                  strokeOpacity=".32"
                  strokeWidth=".7"
                />
              ) : null,
            ),
          )}
          {nodes.map((d, i) => (
            <circle key={i} cx={d.x} cy={d.y} r={d.r} fill={i % 5 === 0 ? '#d39f53' : ink} opacity=".84" />
          ))}
        </>
      )}
      {type === 1 &&
        Array.from({ length: 27 }, (_, i) => (
          <path
            key={i}
            d={`M-20 ${i * 3 + 32} C68 ${i - 36} 68 ${i + 108} 152 ${i * 3 + 22} S235 ${i * 4 + 50} 358 ${i * 2 - 14}`}
            stroke={ink}
            opacity={0.33 + i / 60}
            strokeWidth=".85"
          />
        ))}
      {type === 2 &&
        Array.from({ length: 60 }, (_, i) => {
          const x = i * 6 - 10,
            y = 34 * Math.cos(i / 5),
            a = 45 + y,
            b = 45 - y
          return (
            <g key={i} stroke={ink} opacity={0.4 + 0.4 * Math.abs(y / 32)}>
              <line x1={x} x2={x + 5} y1={a} y2={b} />
              <circle cx={x} cy={a} r={2 + Math.sin(i / 5)} fill={ink} />
              <circle cx={x + 5} cy={b} r={2 - Math.sin(i / 5)} fill="#ffcba9" />
            </g>
          )
        })}
    </svg>
  )
})
export const Atlas = memo(function Atlas() {
  return (
    <svg className="atlas" viewBox="0 0 560 220" fill="none" aria-hidden>
      {Array.from({ length: 50 }, (_, i) => (
        <path
          key={i}
          d={`M${i * 4} 183 C220 ${i * 5 + 35} 222 ${-i * 2} 355 ${i * 2 + 31} S${538 + i * 2} ${204 - i * 4} 595 ${32 - i * 2}`}
          stroke="#488f77"
          strokeWidth=".65"
          opacity=".36"
        />
      ))}
      {Array.from({ length: 14 }, (_, i) => (
        <circle
          key={i}
          cx={225 + i * 24}
          cy={65 + Math.sin(i / 2) * 36}
          r={i % 4 === 0 ? 3 : 1.8}
          fill="#529b85"
          opacity=".55"
        />
      ))}
    </svg>
  )
})
