import { world } from "@minecraft/server";
import { playSound, sendNotification } from "./notifications.js";
import { ensurePlayerScoreEntry, incrementPlayerScore } from "./scoreboard.js";
import { findMilestoneMessage, formatTemplate } from "./text.js";

export function findNearbyMarker(player, scanRadius, markerBlockId) {
  const location = player.location;
  const originX = Math.floor(location.x);
  const originY = Math.floor(location.y);
  const originZ = Math.floor(location.z);
  const dimension = player.dimension;

  // Small cube scan around the player keeps the check deterministic and cheap.
  for (let y = originY - scanRadius.yDown; y <= originY + scanRadius.yUp; y++) {
    for (let x = originX - scanRadius.x; x <= originX + scanRadius.x; x++) {
      for (let z = originZ - scanRadius.z; z <= originZ + scanRadius.z; z++) {
        const block = dimension.getBlock({ x, y, z });
        if (block && block.typeId === markerBlockId) return block;
      }
    }
  }

  return undefined;
}

export function processDiscovery(player, objective, markerBlock, markerReplacement, config) {
  // Replace marker right away to avoid repeated discovery triggers.
  if (markerReplacement) {
    markerBlock.setPermutation(markerReplacement);
  }

  ensurePlayerScoreEntry(player, objective);
  const score = incrementPlayerScore(player, objective);
  const context = { count: score, player: player.name };

  sendNotification(player, config.notifications.discovery, context);
  playSound(player, config.audio.discovery);

  const milestoneMessage = findMilestoneMessage(config.milestones, score);
  if (!milestoneMessage) return;

  const milestoneContext = { ...context, message: milestoneMessage };
  sendNotification(player, config.notifications.milestone, milestoneContext);
  playSound(player, config.audio.milestone);

  if (config.notifications.milestone.broadcastChat) {
    world.sendMessage(
      formatTemplate(config.notifications.milestone.broadcastText, milestoneContext)
    );
  }
}
