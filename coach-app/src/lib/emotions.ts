import { colors } from './theme';

export type Emotion = { word: string; pleasantness: number; energy: number };
export type Quadrant = { key: string; label: string; color: string; emotions: Emotion[] };

const e = (word: string, pleasantness: number, energy: number): Emotion => ({ word, pleasantness, energy });

// Laid out like a mood meter: energy goes up, pleasantness goes right.
export const QUADRANTS: Quadrant[] = [
  {
    key: 'high-unpleasant', label: 'High energy, unpleasant', color: colors.red,
    emotions: [e('stressed', -1.5, 1.8), e('nervous', -0.9, 1.6), e('anxious', -1.2, 1.4),
      e('irritated', -1.6, 1.2), e('restless', -0.8, 1.0), e('frustrated', -1.4, 0.8)],
  },
  {
    key: 'high-pleasant', label: 'High energy, pleasant', color: colors.yellow,
    emotions: [e('excited', 1.6, 1.8), e('energized', 1.2, 1.5), e('motivated', 1.0, 1.2),
      e('proud', 1.4, 1.0), e('happy', 1.6, 0.9), e('hopeful', 0.9, 0.8)],
  },
  {
    key: 'low-unpleasant', label: 'Low energy, unpleasant', color: colors.blue,
    emotions: [e('bored', -0.7, -0.9), e('lonely', -1.4, -0.8), e('sad', -1.5, -1.0),
      e('tired', -0.6, -1.4), e('hopeless', -1.8, -1.6), e('drained', -1.2, -1.7)],
  },
  {
    key: 'low-pleasant', label: 'Low energy, pleasant', color: colors.green,
    emotions: [e('rested', 0.9, -0.6), e('grateful', 1.6, -0.7), e('content', 1.4, -0.8),
      e('calm', 1.0, -1.0), e('relaxed', 1.2, -1.3), e('peaceful', 1.3, -1.6)],
  },
];
