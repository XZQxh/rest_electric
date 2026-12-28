export const teal = '#1bb295',
  blue = '#5688ef',
  orange = '#f3a348',
  purple = '#9874e4',
  rose = '#ea7462'
export const daily = (name, data, color = teal, extras = {}) => ({ name, data, color, ...extras })
export const line = (name, data, color = blue, extras = {}) =>
  daily(name, data, color, { type: 'line', ...extras })
export const dot = (name, data, color) => daily(name, data, color, { type: 'scatter' })
export const money = (name, data, color = purple) => daily(name, data, color, { unit: '元' })
export const shared = ['all', 'days', 'valid', 'clean', 'latest', 'dark', 'dates', 'save', 'preview']
