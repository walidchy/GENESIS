/**
 * An organism's brain as it fired in its latest tick. Node colour is the real activation; line
 * strength is the real signal it carried (source activation × weight). Nothing is animated for
 * effect: when the numbers do not change, neither does the picture.
 */
import type { NetworkReport } from '../../../types/api';
import { GRAZER_COLOR, HUNTER_COLOR } from '../chartColors';
import { senseLabel } from '../labels';

const WIDTH = 336;
const LABEL = 92;
/** Diverging fill: orange below zero, neutral at zero, teal above. */
function tone(value: number): { fill: string; opacity: number } {
  return { fill: value < 0 ? HUNTER_COLOR : GRAZER_COLOR, opacity: Math.min(1, Math.abs(value)) };
}

export function NeuralNet({ network }: { network: NetworkReport }) {
  const { activations, weights, inputs, outputs } = network;
  const tallest = Math.max(...activations.map((layer) => layer.length));
  const height = tallest * 19 + 12;
  const x = (layer: number) =>
    LABEL + 8 + (layer / (activations.length - 1)) * (WIDTH - LABEL - 8 - 62);
  const y = (layer: number, unit: number) => {
    const size = activations[layer]?.length ?? 1;
    return ((unit + 0.5) / size) * (height - 12) + 6;
  };
  const signals = weights.flatMap((matrix, layer) =>
    matrix.flatMap((row, to) =>
      row.map((weight, from) => ({
        layer,
        from,
        to,
        signal: weight * (activations[layer]?.[from] ?? 0),
      })),
    ),
  );
  const strongest = Math.max(0.2, ...signals.map((s) => Math.abs(s.signal)));

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${height}`}
      className="w-full"
      role="img"
      aria-label="Neural network with the activations of the latest tick"
    >
      {signals
        .filter((s) => Math.abs(s.signal) > strongest * 0.06)
        .map((s) => {
          const share = Math.abs(s.signal) / strongest;
          return (
            <line
              key={`${s.layer}-${s.from}-${s.to}`}
              x1={x(s.layer)}
              y1={y(s.layer, s.from)}
              x2={x(s.layer + 1)}
              y2={y(s.layer + 1, s.to)}
              stroke={tone(s.signal).fill}
              strokeWidth={0.4 + 2.2 * share}
              strokeOpacity={0.12 + 0.75 * share}
            />
          );
        })}
      {activations.map((layer, l) =>
        layer.map((value, unit) => {
          const { fill, opacity } = tone(value);
          return (
            <g key={`${l}-${unit}`}>
              <circle
                cx={x(l)}
                cy={y(l, unit)}
                r={5.5}
                className="fill-abyss-600 stroke-abyss-400"
              />
              <circle cx={x(l)} cy={y(l, unit)} r={5.5} fill={fill} fillOpacity={opacity}>
                <title>{value.toFixed(3)}</title>
              </circle>
            </g>
          );
        }),
      )}
      {inputs.map((name, i) => (
        <text
          key={name}
          x={LABEL - 4}
          y={y(0, i) + 3}
          textAnchor="end"
          className="fill-mist-300 font-mono text-[8.5px]"
        >
          {senseLabel(name)}
        </text>
      ))}
      {outputs.map((name, i) => (
        <text
          key={name}
          x={x(activations.length - 1) + 10}
          y={y(activations.length - 1, i) + 3}
          className="fill-mist-100 font-mono text-[9px]"
        >
          {name}
        </text>
      ))}
    </svg>
  );
}
