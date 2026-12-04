export const customerThemes = [
  { id: 'heritage', name: 'Heritage burgundy', mood: 'Classic publishing', accent: '#702233', paper: '#f8f5ed', background: '#eeece6', ink: '#292622', muted: '#514b42', edge: '#e9e2d3', rule: '#d5cbb9' },
  { id: 'ocean', name: 'Ocean blue', mood: 'Calm and considered', accent: '#175575', paper: '#f4f9fc', background: '#ddeaf1', ink: '#182f3d', muted: '#4a6474', edge: '#dce9f0', rule: '#bfd1dc' },
  { id: 'emerald', name: 'Emerald library', mood: 'Rich and scholarly', accent: '#195c45', paper: '#f4f8f3', background: '#e0e9df', ink: '#20352a', muted: '#52695b', edge: '#dfe9de', rule: '#c1d2c2' },
  { id: 'indigo', name: 'Midnight indigo', mood: 'Modern and refined', accent: '#3d4389', paper: '#f6f6fc', background: '#e6e6f2', ink: '#272b43', muted: '#60617b', edge: '#e3e3f0', rule: '#c9c9e0' },
  { id: 'rose', name: 'Rose atelier', mood: 'Soft and expressive', accent: '#963c60', paper: '#fff6f8', background: '#f1e2e7', ink: '#422c35', muted: '#785563', edge: '#f3e2e8', rule: '#dfc2cd' },
  { id: 'slate', name: 'Slate studio', mood: 'Minimal and precise', accent: '#384a60', paper: '#f8fafb', background: '#e4e8ed', ink: '#25313d', muted: '#5e6d7b', edge: '#e4e9ed', rule: '#c7d0d8' },
  { id: 'teal', name: 'Lagoon teal', mood: 'Fresh and welcoming', accent: '#12656b', paper: '#f1faf9', background: '#dcecea', ink: '#203a3b', muted: '#4d6a6b', edge: '#daece9', rule: '#b9d6d3' },
  { id: 'plum', name: 'Royal plum', mood: 'Quiet luxury', accent: '#713c78', paper: '#faf5fc', background: '#ebe0ee', ink: '#382a3d', muted: '#715c78', edge: '#ecdfef', rule: '#d4bfd9' },
  { id: 'copper', name: 'Copper press', mood: 'Warm and crafted', accent: '#8c4529', paper: '#fff8f1', background: '#efe4d9', ink: '#3f3027', muted: '#76604f', edge: '#f1e4d7', rule: '#dbc4b0' },
  { id: 'olive', name: 'Olive archive', mood: 'Earthy and timeless', accent: '#53602c', paper: '#f9faef', background: '#e6e9d8', ink: '#333a25', muted: '#626b4c', edge: '#e9ecd7', rule: '#cbd1b1' },
  { id: 'cobalt', name: 'Cobalt edition', mood: 'Bold and contemporary', accent: '#234fb2', paper: '#f5f8ff', background: '#e1e8f6', ink: '#22304b', muted: '#54688a', edge: '#dfe7f6', rule: '#becee9' },
  { id: 'espresso', name: 'Espresso leather', mood: 'Warm and distinguished', accent: '#614332', paper: '#faf6f0', background: '#e9e1d7', ink: '#352c26', muted: '#726358', edge: '#ece2d5', rule: '#d3c3b1' },
] as const;

export function themeVariables(id?: string) {
  const t = customerThemes.find((theme) => theme.id === id) ?? customerThemes[0];
  return {
    '--site-accent': t.accent, '--site-paper': t.paper, '--site-background': t.background,
    '--site-ink': t.ink, '--site-muted': t.muted, '--site-edge': t.edge, '--site-rule': t.rule,
  };
}
