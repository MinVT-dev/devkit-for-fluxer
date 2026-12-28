import { Client, Events, PermissionFlags, parsePrefixCommand } from '@fluxerjs/core';

const { FLUXER_BOT_TOKEN: token, FLUXER_INSTANCE: instance = 'https://fluxer.com', PREFIX: prefix = '!' } = process.env;
if (!token) {
  console.error('Set FLUXER_BOT_TOKEN, see .env.example');
  process.exit(1);
}

// Reads /.well-known/fluxer, so the same code runs on fluxer.com and self-hosted instances.
const client = await Client.fromDiscovery(instance, {
  // Text people type can't make the bot ping anyone.
  defaultAllowedMentions: { parse: [] },
  // Fluxer has no intents. This is how you get fewer events.
  ignoredEvents: ['TYPING_START', 'PRESENCE_UPDATE'],
});

/** Fluxer has no slash commands yet, so commands are messages that start with the prefix. */
const commands = {
  help: {
    about: 'Lists the commands',
    run: (message) =>
      message.reply(Object.entries(commands).map(([name, { about }]) => `**${prefix}${name}** ${about}`).join('\n')),
  },
  ping: { about: 'Checks that the bot is awake', run: (message) => message.reply('Pong') },
  say: {
    about: 'Repeats your text',
    run: (message, args) => message.reply(args.join(' ') || `Usage: ${prefix}say TEXT`),
  },
  slowmode: {
    about: 'Sets slowmode in seconds',
    permission: 'ManageChannels',
    async run(message, [value]) {
      const seconds = Number(value);
      if (!Number.isInteger(seconds) || seconds < 0 || seconds > 21600) {
        return message.reply(`Usage: ${prefix}slowmode SECONDS (0 to 21600)`);
      }
      const channel = message.channel ?? (await client.channels.fetch(message.channelId));
      await channel.edit({ rateLimitPerUser: seconds });
      return message.reply(seconds ? `Slowmode is ${seconds} seconds` : 'Slowmode is off');
    },
  },
};

async function mayUse(message, permission) {
  if (!permission) return true;
  const guild = await message.resolveGuild();
  if (!guild) return false;
  const member = message.member ?? (await guild.fetchMember(message.author.id));
  const has = (name) => member.permissions.has(PermissionFlags[name]);
  return guild.ownerId === message.author.id || has('Administrator') || has(permission);
}

client.on(Events.MessageCreate, async (message) => {
  // Skipping bots and webhooks stops two bots from answering each other for ever.
  if (message.author.bot || message.webhookId || !message.content) return;
  const parsed = parsePrefixCommand(message.content, prefix);
  const command = parsed && Object.hasOwn(commands, parsed.command) ? commands[parsed.command] : null;
  if (!command) return;
  try {
    if (await mayUse(message, command.permission)) await command.run(message, parsed.args);
    else await message.reply(`You need the ${command.permission} permission for that.`);
  } catch (error) {
    console.error(`${parsed.command} failed:`, error);
    await message.reply("That didn't work. The bot's log says why.").catch(() => {});
  }
});

client.on(Events.Ready, () => console.log(`Ready as ${client.user?.username} on ${instance}`));
client.on(Events.Error, (error) => console.error('Client error:', error));
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, async () => {
    await client.destroy();
    process.exit(0);
  });
}

await client.login(token);
