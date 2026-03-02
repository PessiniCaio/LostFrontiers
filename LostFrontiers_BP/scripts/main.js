import { BlockPermutation, system, world } from "@minecraft/server";
import { LF_CONFIG } from "./config.js";
import {
  applyScoreboardDisplay,
  ensureDiscoveryObjective,
  ensurePlayerScoreEntry,
} from "./lib/scoreboard.js";
import { findNearbyMarker, processDiscovery } from "./lib/discovery.js";

let worldReady = false;
let markerReplacement;
const errorCooldownByPlayer = new Map();

world.afterEvents.worldLoad.subscribe(() => {
  // Resolve native block permutations only after world load.
  markerReplacement = BlockPermutation.resolve(LF_CONFIG.markerReplacementBlockId);

  const objective = ensureDiscoveryObjective(LF_CONFIG.scoreboard);
  applyScoreboardDisplay(objective, LF_CONFIG.scoreboard, LF_CONFIG.debug);
  worldReady = true;

  if (LF_CONFIG.debug) {
    world.sendMessage("[Lost Frontiers] worldLoad complete.");
  }
});

world.afterEvents.playerSpawn.subscribe((event) => {
  if (!event.initialSpawn) return;

  if (worldReady) {
    const objective = ensureDiscoveryObjective(LF_CONFIG.scoreboard);
    ensurePlayerScoreEntry(event.player, objective);
    applyScoreboardDisplay(objective, LF_CONFIG.scoreboard, LF_CONFIG.debug);
  }

  if (LF_CONFIG.sendJoinHint) {
    event.player.sendMessage(
      "[Lost Frontiers] Explore ruins and abandoned outposts to log discoveries."
    );
  }
});

system.runInterval(() => {
  if (!worldReady) return;

  const objective = ensureDiscoveryObjective(LF_CONFIG.scoreboard);
  for (const player of world.getAllPlayers()) {
    try {
      ensurePlayerScoreEntry(player, objective);
      const marker = findNearbyMarker(player, LF_CONFIG.scanRadius, LF_CONFIG.markerBlockId);
      if (marker) {
        processDiscovery(player, objective, marker, markerReplacement, LF_CONFIG);
      }
    } catch (err) {
      if (!LF_CONFIG.debug) continue;

      const now = system.currentTick;
      const last = errorCooldownByPlayer.get(player.id) ?? -9999;
      if (now - last >= 200) {
        player.sendMessage(`[Lost Frontiers] Discovery error: ${err}`);
        errorCooldownByPlayer.set(player.id, now);
      }
    }
  }
}, LF_CONFIG.scanIntervalTicks);
