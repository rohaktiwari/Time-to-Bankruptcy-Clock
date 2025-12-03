import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ChartOptions,
} from 'chart.js';
import { Bar } from 'react-chartjs-2';
import { StressScenario, formatProbability } from '../types';
import './PDSensitivityChart.css';

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
);

interface PDSensitivityChartProps {
  baseDD: number;
  basePD: number;
  scenarios: StressScenario[];
}

export default function PDSensitivityChart({ baseDD, basePD, scenarios }: PDSensitivityChartProps) {
  // Prepare data for the chart
  const labels = ['Base Case', ...scenarios.map(s => formatScenarioName(s.name))];
  const pdValues = [basePD, ...scenarios.map(s => s.default_probability)];
  const ddValues = [baseDD, ...scenarios.map(s => s.distance_to_default)];

  // Color mapping
  const getBarColor = (pd: number): string => {
    if (pd < 0.01) return 'rgba(0, 255, 159, 0.8)';    // Green
    if (pd < 0.05) return 'rgba(255, 190, 11, 0.8)';   // Yellow
    if (pd < 0.15) return 'rgba(255, 107, 53, 0.8)';   // Orange
    return 'rgba(255, 51, 102, 0.8)';                   // Red
  };

  const barColors = pdValues.map(pd => getBarColor(pd));

  const data = {
    labels,
    datasets: [
      {
        label: 'Default Probability',
        data: pdValues.map(v => v * 100), // Convert to percentage
        backgroundColor: barColors,
        borderColor: barColors.map(c => c.replace('0.8', '1')),
        borderWidth: 1,
        borderRadius: 4,
      },
    ],
  };

  const options: ChartOptions<'bar'> = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        display: false,
      },
      tooltip: {
        backgroundColor: '#1a1a26',
        titleColor: '#e8e8ef',
        bodyColor: '#8888a0',
        borderColor: '#2a2a3a',
        borderWidth: 1,
        padding: 12,
        displayColors: false,
        callbacks: {
          label: (context) => {
            const pd = pdValues[context.dataIndex];
            const dd = ddValues[context.dataIndex];
            return [
              `PD: ${formatProbability(pd)}`,
              `DD: ${dd.toFixed(2)}σ`
            ];
          },
        },
      },
    },
    scales: {
      x: {
        grid: {
          display: false,
        },
        ticks: {
          color: '#8888a0',
          font: {
            family: "'JetBrains Mono', monospace",
            size: 10,
          },
        },
      },
      y: {
        grid: {
          color: '#2a2a3a',
        },
        ticks: {
          color: '#8888a0',
          font: {
            family: "'JetBrains Mono', monospace",
            size: 10,
          },
          callback: (value) => `${value}%`,
        },
        title: {
          display: true,
          text: 'Default Probability (%)',
          color: '#55556b',
          font: {
            family: "'JetBrains Mono', monospace",
            size: 10,
          },
        },
      },
    },
  };

  return (
    <div className="pd-chart-container">
      <div className="chart-header">
        <h3 className="chart-title">Stress Scenario Analysis</h3>
        <p className="chart-subtitle">Default probability under adverse conditions</p>
      </div>

      <div className="chart-wrapper">
        <Bar data={data} options={options} />
      </div>

      {/* Scenario details */}
      <div className="scenario-details">
        {scenarios.map((scenario, idx) => (
          <div key={idx} className="scenario-card">
            <div className="scenario-header">
              <span className="scenario-icon">{getScenarioIcon(scenario.name)}</span>
              <span className="scenario-name">{formatScenarioName(scenario.name)}</span>
            </div>
            <p className="scenario-desc">{scenario.description}</p>
            <div className="scenario-metrics">
              <div className="scenario-metric">
                <span className="metric-label">PD</span>
                <span 
                  className="metric-value"
                  style={{ color: getBarColor(scenario.default_probability).replace('0.8', '1') }}
                >
                  {formatProbability(scenario.default_probability)}
                </span>
              </div>
              <div className="scenario-metric">
                <span className="metric-label">DD</span>
                <span className="metric-value">{scenario.distance_to_default.toFixed(2)}σ</span>
              </div>
              <div className="scenario-metric">
                <span className="metric-label">Δ PD</span>
                <span className="metric-value delta">
                  {formatChange(scenario.default_probability, basePD)}
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// Helper functions
function formatScenarioName(name: string): string {
  return name
    .split('_')
    .map(word => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

function getScenarioIcon(name: string): string {
  switch (name) {
    case 'higher_volatility': return '📈';
    case 'higher_debt': return '💳';
    case 'higher_rates': return '📊';
    default: return '⚡';
  }
}

function formatChange(newValue: number, baseValue: number): string {
  if (baseValue === 0) return '+∞';
  const change = ((newValue - baseValue) / baseValue) * 100;
  if (change > 0) return `+${change.toFixed(0)}%`;
  return `${change.toFixed(0)}%`;
}

