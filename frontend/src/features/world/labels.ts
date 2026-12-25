/** Readable names for the engine's sense channels. */
const READABLE: Record<string, string> = {
  food_sin: 'food left/right',
  food_cos: 'food ahead',
  food_proximity: 'food near',
  neighbour_sin: 'other left/right',
  neighbour_cos: 'other ahead',
  energy: 'energy',
  health: 'health',
  thermal: 'heat or cold',
  prey_sin: 'prey left/right',
  prey_cos: 'prey ahead',
  prey_proximity: 'prey near',
  threat_sin: 'threat left/right',
  threat_cos: 'threat ahead',
  threat_proximity: 'threat near',
};

export function senseLabel(name: string): string {
  return READABLE[name] ?? name.replaceAll('_', ' ');
}
