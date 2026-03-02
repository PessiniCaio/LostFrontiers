export function formatTemplate(template, values) {
  let out = template;
  for (const [key, value] of Object.entries(values)) {
    out = out.split(`{${key}}`).join(String(value));
  }
  return out;
}

export function findMilestoneMessage(milestones, score) {
  for (const row of milestones) {
    if (row.score === score) return row.message;
  }
  return "";
}
