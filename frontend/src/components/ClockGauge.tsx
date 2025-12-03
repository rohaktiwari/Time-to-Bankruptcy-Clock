import { RISK_COLORS, formatProbability } from '../types';
import './ClockGauge.css';

interface ClockGaugeProps {
  defaultProbability: number;
  riskLevel: string;
  horizonYears: number;
}

export default function ClockGauge({ defaultProbability, riskLevel, horizonYears }: ClockGaugeProps) {
  // Convert probability to angle (0% = 12 o'clock, 50% = 6 o'clock)
  // We use a logarithmic scale for better visualization of small probabilities
  const getAngle = (prob: number): number => {
    if (prob <= 0) return 0;
    if (prob >= 1) return 180;
    
    // Logarithmic scale: map [0.0001, 1] to [0, 180]
    const minProb = 0.0001;
    const logMin = Math.log10(minProb);
    const logMax = 0; // log10(1) = 0
    const logProb = Math.log10(Math.max(prob, minProb));
    
    const angle = ((logProb - logMin) / (logMax - logMin)) * 180;
    return Math.min(180, Math.max(0, angle));
  };

  const needleAngle = getAngle(defaultProbability);
  const riskColor = RISK_COLORS[riskLevel] || RISK_COLORS['Medium'];

  // Generate tick marks
  const ticks = [
    { prob: 0.0001, label: '0.01%' },
    { prob: 0.001, label: '0.1%' },
    { prob: 0.01, label: '1%' },
    { prob: 0.05, label: '5%' },
    { prob: 0.10, label: '10%' },
    { prob: 0.25, label: '25%' },
    { prob: 0.50, label: '50%' },
  ];

  return (
    <div className="clock-gauge">
      <div className="gauge-container">
        <svg viewBox="0 0 200 120" className="gauge-svg">
          {/* Background arc segments */}
          <defs>
            <linearGradient id="arcGradient" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="var(--color-risk-low)" />
              <stop offset="40%" stopColor="var(--color-risk-medium)" />
              <stop offset="70%" stopColor="var(--color-risk-high)" />
              <stop offset="100%" stopColor="var(--color-risk-critical)" />
            </linearGradient>
            <filter id="glow">
              <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
              <feMerge>
                <feMergeNode in="coloredBlur"/>
                <feMergeNode in="SourceGraphic"/>
              </feMerge>
            </filter>
          </defs>

          {/* Outer arc (background) */}
          <path
            d="M 20 100 A 80 80 0 0 1 180 100"
            fill="none"
            stroke="var(--color-bg-tertiary)"
            strokeWidth="12"
            strokeLinecap="round"
          />

          {/* Gradient arc */}
          <path
            d="M 20 100 A 80 80 0 0 1 180 100"
            fill="none"
            stroke="url(#arcGradient)"
            strokeWidth="8"
            strokeLinecap="round"
            opacity="0.3"
          />

          {/* Active arc up to needle */}
          <path
            d="M 20 100 A 80 80 0 0 1 180 100"
            fill="none"
            stroke={riskColor}
            strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={`${needleAngle * 1.4} 999`}
            filter="url(#glow)"
          />

          {/* Tick marks */}
          {ticks.map((tick, i) => {
            const angle = getAngle(tick.prob);
            const radian = (angle - 90) * (Math.PI / 180);
            const innerRadius = 70;
            const outerRadius = 78;
            const x1 = 100 + innerRadius * Math.cos(radian);
            const y1 = 100 + innerRadius * Math.sin(radian);
            const x2 = 100 + outerRadius * Math.cos(radian);
            const y2 = 100 + outerRadius * Math.sin(radian);
            
            return (
              <line
                key={i}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="var(--color-text-muted)"
                strokeWidth="1"
                opacity="0.5"
              />
            );
          })}

          {/* Center point */}
          <circle
            cx="100"
            cy="100"
            r="6"
            fill="var(--color-bg-card)"
            stroke={riskColor}
            strokeWidth="2"
          />

          {/* Needle */}
          <g transform={`rotate(${needleAngle - 90}, 100, 100)`}>
            <line
              x1="100"
              y1="100"
              x2="100"
              y2="30"
              stroke={riskColor}
              strokeWidth="3"
              strokeLinecap="round"
              filter="url(#glow)"
            />
            <circle
              cx="100"
              cy="100"
              r="4"
              fill={riskColor}
            />
          </g>

          {/* Labels */}
          <text x="15" y="115" className="gauge-label" textAnchor="start">SAFE</text>
          <text x="185" y="115" className="gauge-label" textAnchor="end">RISK</text>
        </svg>

        {/* Center value display */}
        <div className="gauge-value" style={{ color: riskColor }}>
          <span className="value-number">{formatProbability(defaultProbability)}</span>
          <span className="value-label">
            Default Probability
            <br />
            <span className="value-horizon">{horizonYears}Y Horizon</span>
          </span>
        </div>
      </div>

      {/* Risk level indicator */}
      <div className="risk-indicator" style={{ borderColor: riskColor }}>
        <div className="risk-dot" style={{ background: riskColor }} />
        <span className="risk-text">{riskLevel} Risk</span>
      </div>

      {/* Scale legend */}
      <div className="scale-legend">
        {ticks.slice(0, 5).map((tick, i) => (
          <span key={i} className="scale-item">{tick.label}</span>
        ))}
      </div>
    </div>
  );
}

