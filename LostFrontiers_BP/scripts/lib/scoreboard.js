import { world } from "@minecraft/server";

export function ensureDiscoveryObjective(scoreboardConfig) {
  let objective = world.scoreboard.getObjective(scoreboardConfig.objectiveId);
  if (!objective) {
    objective = world.scoreboard.addObjective(
      scoreboardConfig.objectiveId,
      scoreboardConfig.displayName
    );
  }
  return objective;
}

export function applyScoreboardDisplay(objective, scoreboardConfig, debug) {
  if (!scoreboardConfig.autoDisplaySidebar) return;
  try {
    const overworld = world.getDimension("overworld");
    // Command fallback keeps sidebar display reliable across clients/versions.
    overworld.runCommandAsync(`scoreboard objectives setdisplay sidebar ${objective.id}`);
  } catch (err) {
    if (debug) {
      world.sendMessage(`[Lost Frontiers] Failed to set sidebar: ${err}`);
    }
  }
}

export function ensurePlayerScoreEntry(player, objective) {
  try {
    player.runCommandAsync(`scoreboard players add @s ${objective.id} 0`);
  } catch {}

  const identity = player.scoreboardIdentity;
  if (!identity) return;
  const value = objective.getScore(identity);
  if (value === undefined) {
    objective.setScore(identity, 0);
  }
}

export function incrementPlayerScore(player, objective) {
  const identity = player.scoreboardIdentity;
  if (identity) {
    const current = (objective.getScore(identity) ?? 0) + 1;
    objective.setScore(identity, current);
    return current;
  }

  player.runCommandAsync(`scoreboard players add @s ${objective.id} 1`);
  return 1;
}
