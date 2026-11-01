// Runtime registry dump script for the item knowledge base (KubeJS).
// Tested on Minecraft 1.19.2 and compatible with 1.20.1.
//
// Manual four-step flow. In the stable state, /mc_kb_dump handles deployment
// and steps 3-4 automatically:
//   1) mkdir -p <mc_server_dir>/runtime_dump
//      KubeJS JsonIO does not create parent directories automatically.
//   2) Copy this file to <mc_server_dir>/kubejs/server_scripts/, then restart
//      the server.
//   3) Run /researchdump as an in-game OP (permission level >= 2) or from the
//      server console.
//      Output: <mc_server_dir>/runtime_dump/{item,block,entity,fluid,commands}.json
//      The command returns one [rd] DONE {...} summary line when finished. The
//      plugin uses that line as the completion signal; no marker file is used.
//   4) Run /mc_kb_rebuild to rebuild the knowledge base and import the command
//      snapshot. Runtime registries are the authoritative data source.
//
// The plugin never runs /reload. A manual /reload can trigger modpack revalidation
// side effects; prefer a server restart. Increment RD_VERSION whenever this file
// changes so the plugin can reject DONE responses from an older loaded script.
//
// Export registry contents only, without extra logging. A full item dump has
// about 27,000 entries and takes roughly 0.3s / 6MB on the tested server copy.
// The command tree comes from the active dispatcher's getAllUsage method. A
// registered path does not guarantee that the current caller can execute it.

const RD_VERSION = '4'

function rdRegistry() {
  try {
    return Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
  } catch (e) {
    // 1.19.2 没有 BuiltInRegistries，退回 Registry；成员名靠 Rhino 的 Mojmap 重映射
    console.info('[rd] 未找到 BuiltInRegistries，退回 Registry 访问')
    return Java.loadClass('net.minecraft.core.Registry')
  }
}

function rdComponent() {
  return Java.loadClass('net.minecraft.network.chat.Component')
}

function rdSnbt(stack) {
  return stack.save(new (Java.loadClass('net.minecraft.nbt.CompoundTag'))()).toString()
}

// spec = [kind, 注册表字段名, 是否导出 SNBT]
function rdOne(REG, Component, ItemStack, spec) {
  var kind = spec[0]
  var reg = REG[spec[1]]
  if (!reg) throw new Error('注册表字段不存在: ' + spec[1])
  var withStack = spec[2]
  var arr = reg.entrySet().toArray()
  var entries = []
  for (var i = 0; i < arr.length; i++) {
    var value = arr[i].getValue()
    var entry = { kind: kind, id: String(arr[i].getKey()), tkey: '', resolved: '' }
    try { entry.tkey = value.getDescriptionId() } catch (e) { entry.tkey = '' }
    try { entry.resolved = Component.translatable(entry.tkey).getString() } catch (e) { entry.resolved = '' }
    if (withStack) {
      try { entry.stack = rdSnbt(new ItemStack(value)) } catch (e) { entry.stack = '' }
    }
    entries.push(entry)
  }
  return entries
}

// 命令树扁平 usage：dispatcher.getAllUsage 一次 DFS，restricted=false 不做 requires 可见性过滤。
// 输出形如 "foo" / "foo bar" / "foo <count>" / "alias -> foo" / "loop ..."（1.0.18 与 1.1.8 实测一致）。
function rdCommandEntries(ctx) {
  var dispatcher = ctx.source.getServer().getCommands().getDispatcher()
  var usages = dispatcher.getAllUsage(dispatcher.getRoot(), ctx.source, false)
  var entries = []
  for (var i = 0; i < usages.length; i++) {
    var line = String(usages[i]).trim()
    if (!line) continue
    var redirect = ''
    var syntax = line
    var arrow = line.indexOf(' -> ')
    if (arrow > 0) {
      redirect = line.substring(arrow + 4).trim()
      syntax = line.substring(0, arrow).trim()
    } else if (line.length > 3 && line.substring(line.length - 3) === ' ->') {
      // 目标是外部 dispatcher 的 root（usageText 为空）时 Brigadier 输出 "prefix ->"，
      // 不能用可执行语法呈现，按 redirect 标记处理
      redirect = '...'
      syntax = line.substring(0, line.length - 3).trim()
    } else if (line.length > 4 && line.substring(line.length - 4) === ' ...') {
      // redirect 到 root 时 Brigadier 输出 "prefix ..."，拆成 redirect 标记而不是可执行语法
      redirect = '...'
      syntax = line.substring(0, line.length - 4).trim()
    }
    var name = syntax.split(' ')[0]
    if (!name) continue
    var entry = { name: name, syntax: syntax, source: 'unknown', level: null }
    if (redirect) entry.redirect = redirect
    entries.push(entry)
  }
  return entries
}

function rdDump(ctx) {
  var REG = rdRegistry()
  var Component = rdComponent()
  var ItemStack = Java.loadClass('net.minecraft.world.item.ItemStack')
  var started = Date.now()
  var counts = {}
  var failed = []
  var specs = [
    ['item', 'ITEM', true],
    ['block', 'BLOCK', false],
    ['entity', 'ENTITY_TYPE', false],
    ['fluid', 'FLUID', false]
  ]
  for (var s = 0; s < specs.length; s++) {
    var kind = specs[s][0]
    try {
      var entries = rdOne(REG, Component, ItemStack, specs[s])
      counts[kind] = entries.length
      if (entries.length > 0) {
        // 字符串路径直传：KubeJS 的 TypeWrapper 会解析成 Path 并做 verifyFilePath 校验
        JsonIO.write('runtime_dump/' + kind + '.json', {
          kind: kind,
          count: entries.length,
          entries: entries
        })
      }
      console.info('[rd] ' + kind + ' ' + entries.length)
    } catch (e) {
      failed.push(kind)
      console.warn('[rd] ' + kind + ' 导出失败: ' + e)
    }
  }
  // 命令树与四类注册表相互独立：失败只影响 commands 类别，不写空文件、不覆盖旧快照
  try {
    var commandEntries = rdCommandEntries(ctx)
    if (commandEntries.length > 0) {
      JsonIO.write('runtime_dump/commands.json', {
        kind: 'commands',
        schema_version: 1,
        producer: 'kubejs',
        count: commandEntries.length,
        entries: commandEntries
      })
      counts.commands = commandEntries.length
      console.info('[rd] commands ' + commandEntries.length)
    } else {
      failed.push('commands')
      console.warn('[rd] commands 导出失败: 命令树为空')
    }
  } catch (e) {
    failed.push('commands')
    console.warn('[rd] commands 导出失败: ' + e)
  }
  return { version: RD_VERSION, duration_ms: Date.now() - started, counts: counts, failed: failed }
}

ServerEvents.commandRegistry(event => {
  event.register(event.commands.literal('researchdump')
    .requires(source => source.hasPermission(2))
    .executes(ctx => {
      var message
      try {
        message = '[rd] DONE ' + JSON.stringify(rdDump(ctx))
      } catch (e) {
        message = '[rd] FAIL ' + String(e)
      }
      // 命令反馈会随 RCON 响应一起回传，插件靠这一行判断完成（不写标记文件、不轮询）
      try { ctx.source.sendSystemMessage(rdComponent().literal(message)) } catch (e) {}
      return 1
    }))
})
