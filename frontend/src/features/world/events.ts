/** The disturbances a researcher can cause, with what each one really does in the engine. */
import type { ComponentType } from 'react';

import {
  BloomIcon,
  ColdIcon,
  DroughtIcon,
  HeatIcon,
  MeteorIcon,
  MigrationIcon,
} from '../../components/ui/icons';
import type { EventKind, EventSpec } from '../../types/api';

export interface EventTool {
  kind: EventKind;
  label: string;
  /** Plain statement of the rule that will be applied. */
  effect: string;
  spec: EventSpec;
  /** Needs a place: the user clicks the ground first. */
  placed: boolean;
  icon: ComponentType<{ size?: number }>;
}

export const EVENT_TOOLS: EventTool[] = [
  {
    kind: 'meteor',
    label: 'Meteor',
    effect: 'Kills near the centre, injures farther out, burns food and scorches the ground.',
    spec: { kind: 'meteor', strength: 1, radius: 170 },
    placed: true,
    icon: MeteorIcon,
  },
  {
    kind: 'migration',
    label: 'Migration',
    effect: 'Thirty unrelated newcomers with varied genes arrive where you click.',
    spec: { kind: 'migration', count: 30, radius: 90 },
    placed: true,
    icon: MigrationIcon,
  },
  {
    kind: 'drought',
    label: 'Drought',
    effect: 'Food regrows at a tenth of its usual rate for 600 ticks.',
    spec: { kind: 'drought', strength: 0.9, duration: 600 },
    placed: false,
    icon: DroughtIcon,
  },
  {
    kind: 'bloom',
    label: 'Bloom',
    effect: 'Food regrows five times faster for 400 ticks.',
    spec: { kind: 'bloom', strength: 1, duration: 400 },
    placed: false,
    icon: BloomIcon,
  },
  {
    kind: 'heatwave',
    label: 'Heatwave',
    effect: 'The whole world is 18 degrees hotter for 500 ticks.',
    spec: { kind: 'heatwave', strength: 0.72, duration: 500 },
    placed: false,
    icon: HeatIcon,
  },
  {
    kind: 'cold_snap',
    label: 'Cold snap',
    effect: 'The whole world is 18 degrees colder for 500 ticks.',
    spec: { kind: 'cold_snap', strength: 0.72, duration: 500 },
    placed: false,
    icon: ColdIcon,
  },
];
