function Shop({ x, color }: { x: number; color: string }) {
  return (
    <g transform={`translate(${x} 136) skewY(-10)`} style={{ color }}>
      <path
        d="M-20 98L106 98 160 142 34 142Z"
        fill="#102536"
        stroke="currentColor"
      />
      <path d="M0 0H106V105H0Z" fill="#203447" />
      <path d="M106 0L144 32V136L106 105Z" fill="#112032" />
      <path d="M0 0L38 32H144L106 0Z" fill="#385267" />
      <path d="M38 32H144V136H38Z" fill="#24384a" />
      <rect
        x="46"
        y="71"
        width="90"
        height="56"
        fill="currentColor"
        opacity=".78"
        filter="url(#light)"
      />
      {[48, 78, 108].map((i) => (
        <g key={i}>
          <rect x={i} y="74" width="25" height="52" fill="currentColor" />
          <path d={`M${i} 92h25v34h-25Z`} fill="#102032" opacity=".52" />
          <path d={`M${i} 107h25m-25 9h25`} stroke="currentColor" />
        </g>
      ))}
      {Array.from({ length: 10 }, (_, i) => (
        <path
          key={i}
          transform={`translate(${38 + i * 11} 52)`}
          d="M0 0h11l4 17q-5 8-11 0Z"
          fill={i % 2 ? '#365067' : 'currentColor'}
        />
      ))}
      <path
        d="M40 40h102M7 19L29 38V94L7 75Z"
        stroke="currentColor"
        strokeWidth="3"
        fill="#101b2b"
      />
    </g>
  )
}
export default function Route() {
  return (
    <svg viewBox="0 0 600 330" aria-hidden="true">
      <defs>
        <pattern id="mesh" width="80" height="36" patternUnits="userSpaceOnUse">
          <path
            d="M0 18L40 0 80 18 40 36Z"
            fill="none"
            stroke="#57839e"
            opacity=".23"
          />
        </pattern>
        <filter id="light" x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="9" />
        </filter>
        <path id="road" d="M132 244C240 334 356 136 466 236" />
      </defs>
      <rect y="86" width="600" height="242" fill="url(#mesh)" />
      <use
        href="#road"
        stroke="#56ffde"
        strokeWidth="13"
        filter="url(#light)"
        fill="none"
      />
      <use
        href="#road"
        stroke="#87ffe6"
        strokeWidth="2"
        strokeDasharray="6 5"
        fill="none"
      />
      <Shop x={32} color="#ffb379" />
      <Shop x={414} color="#5de5ce" />
      <g className="crate">
        <path d="M-14 -9L0 -16 14 -9V8L0 15 -14 8Z" fill="#ffb067" />
        <path d="M0 -2L14 -9V8L0 15Z" fill="#bc643c" />
        <path d="M-14 -9L0 -16 14 -9 0 -2Z" fill="#ffe3ae" />
        <path d="M-7 -12L7 -5V3" stroke="#fff4cd" strokeWidth="4" fill="none" />
      </g>
    </svg>
  )
}
