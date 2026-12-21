// A schematic route illustration. Land shapes are deliberately simplified.
export function RouteArt() {
  const land =
    'M25 18L37 11 59 12 67 17 75 15 83 22 69 29 61 32 61 40 51 43 45 54 36 51 29 41 18 35 15 25ZM58 54L72 55 84 64 83 75 75 83 70 95 65 90 64 77 58 68ZM82 7L98 6 102 9 93 19 85 18ZM115 29L122 21 127 21 127 13 137 12 140 20 153 16 160 12 178 16 184 12 204 15 211 12 231 22 227 30 218 35 215 46 204 53 198 49 196 59 189 57 182 46 177 47 171 62 166 58 163 47 154 47 149 44 143 46 136 39 123 37 115 38ZM115 42L130 39 144 46 149 56 143 63 137 76 128 81 124 66 116 59 111 53ZM196 71L210 66 218 71 226 79 220 84 203 83 195 79ZM220 49L224 43 227 44 223 51ZM185 61L194 64 206 67 194 68Z'
  return (
    <svg
      className="route-art"
      viewBox="0 0 370 137"
      aria-label="Illustrated route between India and the United Kingdom"
      role="img"
    >
      <defs>
        <pattern
          id="mapdots"
          width="4"
          height="4"
          patternUnits="userSpaceOnUse"
        >
          <circle cx="2" cy="2" r="1.15" fill="#53838a" />
        </pattern>
      </defs>
      <g transform="translate(-49,-11) scale(1.82,1.65)">
        <path d={land} fill="url(#mapdots)" />
      </g>
      <path
        d="M151 45 Q218 4 269 87"
        fill="none"
        stroke="#a0e8db"
        strokeWidth="1.6"
        strokeDasharray="4 5"
      />
      <g transform="translate(214 33) rotate(24)">
        <path
          d="M-15 -1L-5 -2 0 -13 3 -13 2 -2 12 -1Q17 0 12 2L2 3 4 14 1 14 -5 3 -12 3 -15 7 -17 7 -15 1Z"
          fill="#dfed9e"
        />
      </g>
      {[
        [151, 45],
        [269, 87],
      ].map(([x, y]) => (
        <g key={x}>
          <circle
            cx={x}
            cy={y}
            r="9"
            fill="#85d8c0"
            fillOpacity=".15"
            stroke="#81c9ba"
            strokeOpacity=".55"
          />
          <circle cx={x} cy={y} r="4" fill="#b6edcc" />
        </g>
      ))}
      <g
        fontFamily="Arial,sans-serif"
        fontSize="10"
        fontWeight="700"
        letterSpacing="1.3"
        fill="#ddf4f0"
      >
        <rect x="109" y="56" width="51" height="20" rx="4" fill="#173e48" />
        <text x="134" y="70" textAnchor="middle">
          GBR
        </text>
        <rect x="276" y="92" width="44" height="20" rx="4" fill="#173e48" />
        <text x="299" y="106" textAnchor="middle">
          IND
        </text>
      </g>
    </svg>
  )
}
