import { formatTemplate } from "./text.js";

export function playSound(player, soundConfig) {
  if (!soundConfig?.enabled) return;

  const soundId = soundConfig.soundId ?? "random.levelup";
  const volume = soundConfig.volume ?? 1.0;
  const pitch = soundConfig.pitch ?? 1.0;
  player.runCommandAsync(`playsound ${soundId} @s ~ ~ ~ ${volume} ${pitch}`);
}

export function sendNotification(player, notificationConfig, context) {
  if (!notificationConfig?.enabled) return;

  if (notificationConfig.actionbarAlso && notificationConfig.actionbarText) {
    player.onScreenDisplay.setActionBar(formatTemplate(notificationConfig.actionbarText, context));
  }
  if (notificationConfig.chatAlso && notificationConfig.chatText) {
    player.sendMessage(formatTemplate(notificationConfig.chatText, context));
  }

  const mode = notificationConfig.mode ?? "chat";
  if (mode === "chat") {
    if (notificationConfig.chatText) {
      player.sendMessage(formatTemplate(notificationConfig.chatText, context));
    }
    return;
  }

  if (mode === "actionbar") {
    if (notificationConfig.actionbarText) {
      player.onScreenDisplay.setActionBar(formatTemplate(notificationConfig.actionbarText, context));
    }
    if (notificationConfig.chatText) {
      player.sendMessage(formatTemplate(notificationConfig.chatText, context));
    }
    return;
  }

  if (mode === "title") {
    const title = formatTemplate(notificationConfig.titleText ?? "", context);
    const subtitle = formatTemplate(notificationConfig.subtitleText ?? "", context);
    player.onScreenDisplay.setTitle(title, {
      subtitle,
      fadeInDuration: notificationConfig.fadeIn ?? 10,
      stayDuration: notificationConfig.stay ?? 60,
      fadeOutDuration: notificationConfig.fadeOut ?? 20,
    });
    return;
  }

  if (mode === "titleraw") {
    const title = formatTemplate(notificationConfig.titleText ?? "", context);
    const subtitle = formatTemplate(notificationConfig.subtitleText ?? "", context);
    const timesCmd = `titleraw @s times ${notificationConfig.fadeIn ?? 10} ${notificationConfig.stay ?? 60} ${notificationConfig.fadeOut ?? 20}`;
    const titleCmd = `titleraw @s title ${JSON.stringify({ rawtext: [{ text: title }] })}`;
    const subtitleCmd = `titleraw @s subtitle ${JSON.stringify({ rawtext: [{ text: subtitle }] })}`;
    player.runCommandAsync(timesCmd);
    player.runCommandAsync(titleCmd);
    if (subtitle.length > 0) {
      player.runCommandAsync(subtitleCmd);
    }
  }
}
