export function greeting(name) {
  const trimmed = typeof name === 'string' ? name.trim() : '';
  return `Hello, ${trimmed || 'world'}!`;
}
