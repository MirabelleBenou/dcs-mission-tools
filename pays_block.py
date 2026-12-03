#!/usr/bin/env python3
"""Bloc « DÉPLACEMENT DE PAYS DE LA SUITE » — une seule source pour la mécanique qui déplace un groupe d'unités d'un pays à un autre
(donc parfois d'un camp à un autre) dans le texte d'un fichier `mission`, paramétrée par la catégorie d'unités.

Rend le texte JavaScript du bloc : les lecteurs d'arbre (lxGet, lxScalar, lxEntryOf, lxEntryNames, lxCoalitions, lxCampTables), le parcours
des groupes lxWalkGroups(ast, struct, cats, unitFn), les camps (cntCampOrder, cntCampOf), l'index des liens d'un groupe à son camp
(lxTaskTargets, lxRuleRefs, lxBuildCampIndex(ast, cats, baseOf)), les écrivains de texte (lxIndentAt … lxNewEntryText, lxLuaString), les
patches d'un déplacement (lxCountryPatches, lxCampPatches, lxCheckPatches) et la part pays/camp/entrées/listes du contrôle d'après écriture
(lxVerifyUnitCountry, lxVerifyCountryStructure). Origine : le chemin du déplacement de pays du Loadout Editor, sorti du module le
3 décembre 2026 ; son comportement est inchangé, à l'octet du .miz écrit.
Contrat : le bloc est du JavaScript pur — ni état de la page, ni textes traduits, ni DOM, ni table de données (types de pays, noms
d'aérodromes). Il s'appuie seulement sur `DCS_TOKENIZER` et `DCS_PARSER`, que chaque module porte devant lui. Ce qui est propre à un
module lui est demandé par crochets : `unitFn` (les champs d'une unité), `baseOf` (la base d'un groupe), `opts.checkWalk` (la cohérence de
la marche), `opts.groupPatches` (les patches du corps d'un groupe déplacé) et `opts.wantedExtra` (ce que le module ajoute à ce qu'il attend
de l'écriture).
Le bloc est identique à l'octet dans chaque module qui le porte (PAYS_BLOCK_MODULES de build_mission_tools.py) : le build le garde (build
en code 1 sinon), et tests/test_pays_block.py le fait tourner sous Node.

Usage (par le build) : from pays_block import build_block ; texte = build_block()
"""

BLOCK_BEGIN = '/* ===== DEPLACEMENT DE PAYS DE LA SUITE ===== */'
BLOCK_END = '/* ===== FIN DU DEPLACEMENT DE PAYS ===== */'

_JS = r"""
// ═══════════════════════════════════════════════════════════════
// LECTEURS D'ARBRE
// ═══════════════════════════════════════════════════════════════
function lxGet(tableNode, key) {
  if (!tableNode || tableNode.kind !== 'table') return undefined;
  for (const e of tableNode.entries) {
    if (!e.key) continue;
    if (typeof key === 'string' && (e.key.kind === 'ident' || e.key.kind === 'string') && e.key.value === key) return e.value;
    if (typeof key === 'number' && e.key.kind === 'int' && e.key.value === key) return e.value;
  }
  return undefined;
}

function lxScalar(node) {
  if (!node) return undefined;
  if (node.kind === 'number' || node.kind === 'string' || node.kind === 'bool' || node.kind === 'ident') return node.value;
  return undefined;
}

// L'entrée (clé et valeur) de la table `table` dont la clé est `key`, ou undefined.
function lxEntryOf(table, key) {
  if (!table || table.kind !== 'table') return undefined;
  for (const e of table.entries) {
    if (e.key && (e.key.kind === 'ident' || e.key.kind === 'string') && e.key.value === key) return e;
  }
  return undefined;
}

// ═══════════════════════════════════════════════════════════════
// PARCOURS DES GROUPES ET LECTURE DES CAMPS
// ═══════════════════════════════════════════════════════════════
// `struct`, quand il est donné, reçoit la structure des pays (nœuds de l'arbre) pour l'écriture : par camp, la table `country`
// et, par entrée de pays, ses catégories de `cats` avec la table `group` et la liste de ses groupes ; `otherGroups` compte les
// groupes des catégories hors `cats`.
// ast : le `mission` ou son assignation ; cats : les catégories parcourues, dans l'ordre ('plane', 'helicopter', 'vehicle', 'ship',
// 'static') ; unitFn(un, rec) (facultatif) : reçoit le nœud de l'unité et son enregistrement de base, et rend les champs que le module
// y ajoute (un objet). Rend un enregistrement par unité, dans l'ordre du fichier : { unitId, name, type, coalition, country, countryId,
// category, groupId, groupName, gk, rank } et les champs de unitFn. gk : rang du groupe dans le parcours (les groupes sans table
// `units` n'en ont pas, et ne comptent pas).
function lxWalkGroups(ast, struct, cats, unitFn) {
  const mission = ast.kind === 'assignment' ? ast.value : ast;
  const out = [];
  const coalNode = lxGet(mission, 'coalition');
  if (!coalNode) return out;
  let gk = 0;   // rang du groupe dans le parcours (les groupes sans table `units` n'en ont pas)
  for (const coalKey of ['blue', 'red', 'neutrals']) {
    const side = lxGet(coalNode, coalKey);
    if (!side) continue;
    const countries = lxGet(side, 'country');
    if (!countries || countries.kind !== 'table') continue;
    const sInfo = struct ? (struct[coalKey] = { table: countries, entries: [] }) : null;
    for (const ce of countries.entries) {
      const country = lxScalar(lxGet(ce.value, 'name'));
      const countryId = lxScalar(lxGet(ce.value, 'id'));
      let eInfo = null;
      if (sInfo) {
        eInfo = { ce, id: countryId, name: country, cats: {}, otherGroups: 0 };
        sInfo.entries.push(eInfo);
        if (ce.value.kind === 'table') {
          for (const oe of ce.value.entries) {
            if (!oe.key || oe.key.kind !== 'string' || cats.indexOf(oe.key.value) >= 0) continue;
            const og = lxGet(oe.value, 'group');
            if (og && og.kind === 'table') eInfo.otherGroups += og.entries.length;
          }
        }
      }
      for (const category of cats) {
        const catNode = lxGet(ce.value, category);
        if (!catNode) continue;
        const groups = lxGet(catNode, 'group');
        const cInfo = eInfo ? (eInfo.cats[category] = { catNode, catEntry: lxEntryOf(ce.value, category), groups: (groups && groups.kind === 'table') ? groups : null, list: [] }) : null;
        if (!groups || groups.kind !== 'table') continue;
        for (const ge of groups.entries) {
          const groupNode = ge.value;
          const item = cInfo ? { ge, gk: null } : null;
          if (item) cInfo.list.push(item);
          const groupName = lxScalar(lxGet(groupNode, 'name'));
          const groupId = lxScalar(lxGet(groupNode, 'groupId'));
          const units = lxGet(groupNode, 'units');
          if (!units || units.kind !== 'table') continue;
          const myGk = gk++;
          if (item) item.gk = myGk;
          let rank = 0;
          for (const ue of units.entries) {
            const un = ue.value;
            if (!un || un.kind !== 'table') continue;
            const rec = {
              unitId:     lxScalar(lxGet(un, 'unitId')),
              name:       lxScalar(lxGet(un, 'name')),
              type:       lxScalar(lxGet(un, 'type')),
              coalition:  coalKey,
              country,
              countryId,
              category,
              groupId,
              groupName,
              gk:         myGk,
              rank:       rank++,
            };
            out.push(typeof unitFn === 'function' ? Object.assign(rec, unitFn(un, rec)) : rec);
          }
        }
      }
    }
  }
  return out;
}

// Le nom écrit par chaque entrée de pays du fichier : { blue: { <id>: nom }, red: {…}, neutrals: {…} } (le nom de la donnée ne vaut que
// pour une entrée neuve : un autre outil peut écrire « Combined Joint Task Forces Blue » là où la donnée dit « CJTF Blue »).
function lxEntryNames(ast) {
  const mission = ast.kind === 'assignment' ? ast.value : ast;
  const res = { blue: {}, red: {}, neutrals: {} };
  const coalNode = lxGet(mission, 'coalition');
  if (!coalNode) return res;
  for (const key of ['blue', 'red', 'neutrals']) {
    const side = lxGet(coalNode, key);
    const countries = side ? lxGet(side, 'country') : null;
    if (!countries || countries.kind !== 'table') continue;
    for (const ce of countries.entries) {
      const id = lxScalar(lxGet(ce.value, 'id')), name = lxScalar(lxGet(ce.value, 'name'));
      if (typeof id === 'number' && typeof name === 'string' && res[key][id] === undefined) res[key][id] = name;
    }
  }
  return res;
}

// Les id de pays de chaque camp (mission.coalitions) : { blue: [...], red: [...], neutrals: [...] }
function lxCoalitions(ast) {
  const mission = ast.kind === 'assignment' ? ast.value : ast;
  const res = { blue: [], red: [], neutrals: [] };
  const node = lxGet(mission, 'coalitions');
  if (!node || node.kind !== 'table') return res;
  for (const key of ['blue', 'red', 'neutrals']) {
    const side = lxGet(node, key);
    if (!side || side.kind !== 'table') continue;
    for (const e of side.entries) if (e.value && e.value.kind === 'number') res[key].push(e.value.value);
  }
  return res;
}

// Les camps dont le fichier a une table `country` sous coalition.<camp> : { blue: bool, red: bool, neutrals: bool }. Un camp sans cette
// table (pydcs et les générateurs qui s'appuient sur lui l'omettent pour un camp sans unité) ne peut recevoir aucun groupe.
function lxCampTables(ast) {
  const mission = ast.kind === 'assignment' ? ast.value : ast;
  const res = { blue: false, red: false, neutrals: false };
  const coalNode = lxGet(mission, 'coalition');
  if (!coalNode) return res;
  for (const key of ['blue', 'red', 'neutrals']) {
    const side = lxGet(coalNode, key);
    const countries = side ? lxGet(side, 'country') : null;
    res[key] = !!(countries && countries.kind === 'table');
  }
  return res;
}

// ═══════════════════════════════════════════════════════════════
// CAMPS ET LIENS D'UN GROUPE À SON CAMP — FONCTIONS PURES
// ═══════════════════════════════════════════════════════════════
// Les camps dans l'ordre d'affichage : `first` d'abord, puis bleu, rouge, neutres.
function cntCampOrder(first) {
  const all = ['blue', 'red', 'neutrals'];
  return all.indexOf(first) >= 0 ? [first].concat(all.filter(c => c !== first)) : all;
}

// Le camp de mission.coalitions qui porte le pays `id` (celui de `first` d'abord), ou null.
function cntCampOf(coalitions, id, first) {
  for (const c of cntCampOrder(first)) if (coalitions && coalitions[c] && coalitions[c].indexOf(id) >= 0) return c;
  return null;
}

// Les groupId visés par les tâches de `node` (tout ce qui est dessous) : une table qui porte `params.groupId`, la tâche EPLRS exceptée
// (son groupId est la liaison de données, pas une cible).
function lxTaskTargets(node, out) {
  if (!node || node.kind !== 'table') return;
  const params = lxGet(node, 'params');
  if (params && params.kind === 'table') {
    const gid = lxScalar(lxGet(params, 'groupId'));
    if (typeof gid === 'number' && lxScalar(lxGet(node, 'id')) !== 'EPLRS') out.add(gid);
  }
  for (const e of node.entries) lxTaskTargets(e.value, out);
}

// Ce qu'une règle de déclencheur cite : les clés `group` (groupId), les clés `unit` (unitId) et toutes ses chaînes, n'importe où dedans.
function lxRuleRefs(node, refs) {
  if (!node) return;
  if (node.kind === 'string') { refs.strings.push(node.value); return; }
  if (node.kind !== 'table') return;
  for (const e of node.entries) {
    if (e.key && (e.key.kind === 'ident' || e.key.kind === 'string') && e.value && e.value.kind === 'number') {
      if (e.key.value === 'group') refs.groups.add(e.value.value);
      else if (e.key.value === 'unit') refs.units.add(e.value.value);
    }
    lxRuleRefs(e.value, refs);
  }
}

// L'index des liens : Map<gk, { base, targetedBy, targets, triggers }> pour chaque groupe des catégories `cats` (gk : le rang du
// parcours de lxWalkGroups). ast : le `mission` ; baseOf(first, rec, unitOf) (facultatif) : rend la base du groupe, ou null — `first` : le
// premier point de sa route (une table), `rec` : { camp, node, name, groupId, … }, `unitOf` : Map<unitId, { camp, name }> de toutes les
// unités du fichier. Sans crochet, la base vaut null.
function lxBuildCampIndex(ast, cats, baseOf) {
  const index = new Map();
  const mission = ast.kind === 'assignment' ? ast.value : ast;
  const coalNode = lxGet(mission, 'coalition');
  if (!coalNode) return index;
  // tous les groupes, toutes catégories et tous camps ; toutes les unités par unitId
  const groups = [], byNode = new Map(), unitOf = new Map(), byId = new Map();
  for (const camp of ['blue', 'red', 'neutrals']) {
    const countries = lxGet(lxGet(coalNode, camp), 'country');
    if (!countries || countries.kind !== 'table') continue;
    for (const ce of countries.entries) {
      if (!ce.value || ce.value.kind !== 'table') continue;
      for (const oe of ce.value.entries) {
        if (!oe.key || (oe.key.kind !== 'string' && oe.key.kind !== 'ident')) continue;
        const gt = lxGet(oe.value, 'group');
        if (!gt || gt.kind !== 'table') continue;
        for (const ge of gt.entries) {
          const node = ge.value;
          if (!node || node.kind !== 'table') continue;
          const rec = { camp, node, name: lxScalar(lxGet(node, 'name')), groupId: lxScalar(lxGet(node, 'groupId')), unitIds: [], targets: new Set() };
          const units = lxGet(node, 'units');
          if (units && units.kind === 'table') {
            for (const ue of units.entries) {
              const un = ue.value;
              if (!un || un.kind !== 'table') continue;
              const unitId = lxScalar(lxGet(un, 'unitId'));
              if (typeof unitId === 'number') {
                rec.unitIds.push(unitId);
                if (!unitOf.has(unitId)) unitOf.set(unitId, { camp, name: lxScalar(lxGet(un, 'name')) });
              }
            }
          }
          const route = lxGet(node, 'route');
          if (route) lxTaskTargets(route, rec.targets);
          groups.push(rec);
          byNode.set(node, rec);
          if (typeof rec.groupId === 'number') { if (!byId.has(rec.groupId)) byId.set(rec.groupId, []); byId.get(rec.groupId).push(rec); }
        }
      }
    }
  }
  // les règles de déclencheur
  const rules = [];
  const trig = lxGet(mission, 'trigrules');
  if (trig && trig.kind === 'table') {
    for (const e of trig.entries) {
      const refs = { groups: new Set(), units: new Set(), strings: [] };
      lxRuleRefs(e.value, refs);
      rules.push(refs);
    }
  }
  const nameOf = rec => (typeof rec.name === 'string' && rec.name !== '') ? rec.name : '#' + rec.groupId;
  const uniq = list => [...new Set(list)].sort();
  const struct = {};
  lxWalkGroups(ast, struct, cats, null);
  for (const camp of Object.keys(struct)) {
    for (const en of struct[camp].entries) {
      for (const cat of Object.keys(en.cats)) {
        for (const item of en.cats[cat].list) {
          if (item.gk === null) continue;
          const rec = byNode.get(item.ge.value);
          if (!rec) continue;
          let base = null;
          const route = lxGet(rec.node, 'route');
          const pts = route ? lxGet(route, 'points') : null;
          const first = pts && pts.kind === 'table' && pts.entries.length ? (lxGet(pts, 1) || pts.entries[0].value) : null;
          if (typeof baseOf === 'function' && first && first.kind === 'table') {
            const b = baseOf(first, rec, unitOf);
            if (b !== undefined) base = b;
          }
          const targetedBy = [];
          if (typeof rec.groupId === 'number') for (const o of groups) if (o !== rec && o.targets.has(rec.groupId)) targetedBy.push(nameOf(o));
          const targets = [];
          for (const gid of rec.targets) {
            const hit = byId.get(gid);
            if (hit && hit.length) for (const o of hit) targets.push(nameOf(o)); else targets.push('#' + gid);
          }
          const unitSet = new Set(rec.unitIds);
          const triggers = [];
          rules.forEach((r, i) => {
            let cited = typeof rec.groupId === 'number' && r.groups.has(rec.groupId);
            if (!cited) for (const id of unitSet) if (r.units.has(id)) { cited = true; break; }
            if (!cited && typeof rec.name === 'string' && rec.name !== '') {
              cited = r.strings.some(x => x === rec.name || x.indexOf('"' + rec.name + '"') >= 0 || x.indexOf("'" + rec.name + "'") >= 0);
            }
            if (cited) triggers.push(i + 1);
          });
          index.set(item.gk, { base, targetedBy: uniq(targetedBy), targets: uniq(targets), triggers });
        }
      }
    }
  }
  return index;
}

// ═══════════════════════════════════════════════════════════════
// ÉCRITURE : DÉPLACER DES GROUPES D'UN PAYS À L'AUTRE
// ═══════════════════════════════════════════════════════════════
// Retrait (tabulations) de la ligne où commence une valeur : le texte réécrit s'y aligne.
function lxIndentAt(src, offset) {
  const ls = src.lastIndexOf('\n', offset - 1) + 1;
  let n = 0;
  while (src[ls + n] === '\t') n++;
  return n;
}

// ── Pays : déplacer des groupes d'un pays à l'autre (écriture) ──────────────────────────────────────────────
// Le moteur patche par positions (applyPatches) : un déplacement s'exprime en patches qui ne se recouvrent pas — la table `group`
// d'un pays réécrite en entier (clés 1…m), une catégorie ou une entrée de pays retirée, une entrée neuve ajoutée à la fin, les
// clés des entrées de pays renumérotées. Les patches d'emport, de livrée et d'indicatif d'un groupe sont appliqués à son texte
// avant qu'il change de place.
function lxLineStart(src, offset) { return src.lastIndexOf('\n', offset - 1) + 1; }
function lxTabs(n) { return '\t'.repeat(n); }
function lxRange(a, b, str) { return { pos: { start: { offset: a }, end: { offset: b } }, newValueStr: str }; }

// Le premier caractère qui compte à partir de `from` (blancs et commentaires `--` jusqu'à la fin de la ligne sautés), '' en fin de texte.
function lxNextChar(src, from) {
  let i = from;
  for (;;) {
    while (i < src.length && ' \t\r\n'.indexOf(src[i]) >= 0) i++;
    if (src[i] === '-' && src[i + 1] === '-') { while (i < src.length && src[i] !== '\n') i++; continue; }
    return i < src.length ? src[i] : '';
  }
}

// Bornes d'une entrée de table : du début de sa ligne (clé précédée de tabulations seulement) à la fin de la ligne de fermeture,
// retour à la ligne compris ; `digits` : la place du numéro de « -- end of [n] », s'il y en a un. La dernière entrée d'une table peut
// n'avoir aucune virgule (format de pydcs) : la valeur finit alors la ligne (blancs et un commentaire au plus) et le « } » de la table suit.
function lxEntryExtent(src, entry) {
  if (!entry || !entry.keyPos) throw new Error('entrée sans clé');
  const ks = entry.keyPos.start.offset;
  const ls = lxLineStart(src, ks);
  if (!/^\t*$/.test(src.slice(ls, ks))) throw new Error('début d\'entrée : ligne inattendue');
  const ve = entry.value.pos.end.offset;
  const tail = src.slice(ve, ve + 400);
  let m = /^,[ \t]*(?:--[^\r\n]*)?\r?\n/.exec(tail);
  if (!m) {
    m = /^[ \t]*(?:--[^\r\n]*)?\r?\n/.exec(tail);
    if (!m || lxNextChar(src, ve + m[0].length) !== '}') throw new Error('fin d\'entrée : ligne inattendue');
  }
  let digits = null;
  const d = /-- end of \[(\d+)\]/.exec(m[0]);
  if (d) {
    const from = ve + d.index + d[0].indexOf(d[1]);
    digits = { start: from, end: from + d[1].length };
  }
  return { start: ls, end: ve + m[0].length, digits };
}

// Début de la ligne qui ferme une table (son « } » n'est précédé que de tabulations) : le point où ajouter une entrée à la fin.
function lxCloseLine(src, table) {
  const close = table.pos.end.offset - 1;
  const ls = lxLineStart(src, close);
  if (src[close] !== '}' || !/^\t*$/.test(src.slice(ls, close))) throw new Error('fermeture de table : ligne inattendue');
  return ls;
}

// Où poser la virgule qui manque au dernier champ de `table` avant d'y ajouter une entrée : juste après sa valeur (format de pydcs, pas
// de virgule après le dernier champ). -1 : table vide, ou dernier champ déjà suivi d'un séparateur (format de l'éditeur de DCS).
function lxMissingComma(src, table) {
  if (!table.entries.length) return -1;
  const ve = table.entries[table.entries.length - 1].value.pos.end.offset;
  const c = lxNextChar(src, ve);
  return c === ',' || c === ';' ? -1 : ve;
}

// Retire de `patches` ceux qui tombent dans [a, b) et les rend ; un patch à cheval sur une borne est une erreur.
function lxTake(patches, a, b) {
  const inner = [];
  for (let i = patches.length - 1; i >= 0; i--) {
    const p = patches[i];
    const s = p.pos.start.offset, e = p.pos.end.offset;
    if (s >= a && e <= b) { inner.push(p); patches.splice(i, 1); }
    else if (s < b && e > a) throw new Error('patch à cheval sur un groupe');
  }
  return inner;
}

// Le texte [a, b) de src avec les patches `inner` (positions absolues) appliqués.
function lxSlice(src, a, b, inner) {
  let s = src.slice(a, b);
  for (const p of inner.slice().sort((x, y) => y.pos.start.offset - x.pos.start.offset)) {
    s = s.slice(0, p.pos.start.offset - a) + p.newValueStr + s.slice(p.pos.end.offset - a);
  }
  return s;
}

// La table `group` d'un pays : ses groupes dans l'ordre voulu, clés 1…m, dans la forme du jeu. `ind` : retrait de la ligne de la table.
function lxGroupsText(ind, bodies) {
  let out = '{\n';
  bodies.forEach((b, i) => {
    out += lxTabs(ind + 1) + '[' + (i + 1) + '] = \n' + lxTabs(ind + 1) + b + ', -- end of [' + (i + 1) + ']\n';
  });
  return out + lxTabs(ind) + '}';
}

// Une catégorie neuve (de `cats`) et sa table `group` ; `c` : retrait de la ligne de la catégorie.
function lxCatText(c, cat, bodies) {
  return lxTabs(c) + '["' + cat + '"] = \n' + lxTabs(c) + '{\n' +
    lxTabs(c + 1) + '["group"] = \n' + lxTabs(c + 1) + lxGroupsText(c + 1, bodies) + ', -- end of ["group"]\n' +
    lxTabs(c) + '}, -- end of ["' + cat + '"]\n';
}

// Une entrée de pays neuve : id, nom, puis ses catégories. `ci` : retrait de la ligne de l'entrée.
function lxNewEntryText(ci, key, id, name, cats) {
  let s = lxTabs(ci) + '[' + key + '] = \n' + lxTabs(ci) + '{\n' +
    lxTabs(ci + 1) + '["id"] = ' + id + ',\n' + lxTabs(ci + 1) + '["name"] = ' + lxLuaString(name) + ',\n';
  for (const [cat, bodies] of cats) s += lxCatText(ci + 1, cat, bodies);
  return s + lxTabs(ci) + '}, -- end of [' + key + ']\n';
}

// Le guillemetage d'une chaîne Lua, propre au bloc : rend exactement ce que le sérialiseur du module rend pour une chaîne
// (guillemets, barre oblique inverse, \n et \r échappés, les autres caractères sous U+0020 en \ddd sur trois chiffres).
function lxLuaString(s) {
  let out = '';
  for (const ch of String(s)) {
    const c = ch.codePointAt(0);
    if (ch === '\\') out += '\\\\';
    else if (ch === '"') out += '\\"';
    else if (ch === '\n') out += '\\n';
    else if (ch === '\r') out += '\\r';
    else if (c < 32) out += '\\' + String(c).padStart(3, '0');
    else out += ch;
  }
  return '"' + out + '"';
}

// Ajoute à `patches` ceux des déplacements `moves` (et retire ceux qu'ils absorbent) ; remplit `wanted` pour le contrôle d'après écriture.
// moves : [{ gk, camp, toCamp, category, toId, toName, members, … }] (members : les enregistrements du parcours, dans l'ordre du groupe) ;
// wanted : { country: Map, camps, entries, lists } ; opts : { cats : les catégories du module ; unitFn : la marche de lxWalkGroups ;
// checkWalk(walk) : le contrôle de cohérence de la marche, que le module fournit (il lève une erreur) ; groupPatches(src, mv) : les patches
// du corps d'un groupe déplacé (positions absolues dans src) ; wantedExtra(u, i, mv) : les champs que le module ajoute à wanted.country }.
function lxCountryPatches(src, moves, patches, wanted, opts) {
  const { tokens, errors } = DCS_TOKENIZER.tokenize(src);
  if (errors.length > 0) throw new Error('tokeniseur : ' + errors[0].message);
  const ast = DCS_PARSER.parse(tokens);
  const struct = {};
  const walk = lxWalkGroups(ast, struct, opts.cats, opts.unitFn);
  if (typeof opts.checkWalk === 'function') opts.checkWalk(walk);
  const where = new Map();
  for (const camp of Object.keys(struct)) {
    struct[camp].entries.forEach((en, ei) => {
      for (const cat of Object.keys(en.cats)) en.cats[cat].list.forEach(item => { if (item.gk !== null) where.set(item.gk, { camp, ei, cat, item }); });
    });
  }
  // les camps touchés : celui de départ et celui d'arrivée de chaque déplacement
  const camps = [];
  for (const mv of moves) for (const c of [mv.camp, mv.toCamp]) if (camps.indexOf(c) < 0) camps.push(c);
  wanted.camps = new Map();    // camp -> nombre d'entrées de pays attendu
  wanted.entries = [];         // { camp, id, exists }
  wanted.lists = [];           // { camp, id, cat, count } : tables `group` attendues
  // toutes les réécritures de tables sont rassemblées avant d'être poussées : un groupe qui change de camp est pris dans le texte d'origine,
  // où `lxTake` refuserait un patch à cheval sur la réécriture de la table de son camp de départ
  const outAll = [];
  for (const camp of camps) lxCampPatches(src, struct, camp, moves, where, patches, wanted, outAll, opts);
  for (const p of outAll) patches.push(p);
  for (const mv of moves) {
    // une entrée existante garde son nom : c'est celui que la vérification attend ; le nom de la table n'est écrit que pour une entrée neuve
    const ex = struct[mv.toCamp] ? struct[mv.toCamp].entries.find(en => en.id === mv.toId) : null;
    const wantName = ex && typeof ex.name === 'string' ? ex.name : mv.toName;
    mv.members.forEach((u, i) => {
      wanted.country.set(u.unitId, Object.assign({ id: mv.toId, name: wantName, camp: mv.toCamp, category: mv.category }, typeof opts.wantedExtra === 'function' ? opts.wantedExtra(u, i, mv) : null));
    });
  }
}

// Les réécritures du camp `camp` : il perd les groupes de `moves` qui en partent (mv.camp) et reçoit ceux qui y arrivent (mv.toCamp) ; les
// patchs de réécriture sont rendus dans `outAll` (`patches` ne sert qu'à prendre ceux des groupes déplacés). Un déplacement dans le même camp est les deux à la fois. `opts` : voir lxCountryPatches.
function lxCampPatches(src, struct, camp, moves, where, patches, wanted, outAll, opts) {
  const S = struct[camp];
  if (!S) throw new Error('camp sans table country : ' + camp);
  const finals = new Map();          // 'ei|cat' -> groupes de la table `group` après les déplacements
  const touched = new Set();         // entrées de pays touchées
  const fresh = [];                  // entrées de pays à créer : { id, name, cats: Map(cat -> items) }
  const getFinal = (ei, cat) => {
    const k = ei + '|' + cat;
    if (!finals.has(k)) { const info = S.entries[ei].cats[cat]; finals.set(k, info ? info.list.slice() : []); }
    return finals.get(k);
  };
  for (const mv of moves) {
    const leaving = mv.camp === camp, arriving = mv.toCamp === camp;
    if (!leaving && !arriving) continue;
    const w = where.get(mv.gk);
    if (!w || w.camp !== mv.camp) throw new Error('groupe introuvable : ' + mv.gk);
    if (leaving) {
      const from = getFinal(w.ei, w.cat);
      const at = from.indexOf(w.item);
      if (at < 0) throw new Error('groupe absent de sa table : ' + mv.gk);
      from.splice(at, 1);
      touched.add(w.ei);
    }
    if (!arriving) continue;
    const srcInfo = struct[mv.camp].entries[w.ei].cats[w.cat];
    const item = { ge: w.item.ge, gk: mv.gk, mv, srcInd: lxIndentAt(src, srcInfo.groups.pos.start.offset) };
    const di = S.entries.findIndex(en => en.id === mv.toId);
    if (di >= 0) { getFinal(di, w.cat).push(item); touched.add(di); }
    else {
      let ne = fresh.find(x => x.id === mv.toId);
      if (!ne) { ne = { id: mv.toId, name: mv.toName, cats: new Map() }; fresh.push(ne); }
      if (!ne.cats.has(w.cat)) ne.cats.set(w.cat, []);
      ne.cats.get(w.cat).push(item);
    }
  }
  // une entrée sans plus aucun groupe (aucune catégorie qui en porte) est retirée
  const removed = new Set();
  for (const ei of touched) {
    const en = S.entries[ei];
    let n = en.otherGroups;
    for (const cat of opts.cats) {
      const k = ei + '|' + cat;
      n += finals.has(k) ? finals.get(k).length : (en.cats[cat] ? en.cats[cat].list.length : 0);
    }
    if (n === 0) removed.add(ei);
  }
  const out = [];
  const appended = [];               // tables où une entrée est ajoutée à la fin : leur dernier champ doit avoir son séparateur
  const bodyOf = item => {
    const a = item.ge.value.pos.start.offset, b = item.ge.value.pos.end.offset;
    const inner = lxTake(patches, a, b);
    if (item.mv && typeof opts.groupPatches === 'function') for (const p of opts.groupPatches(src, item.mv)) inner.push(p);
    return lxSlice(src, a, b, inner);
  };
  const sameInd = (items, ind) => { for (const it of items) if (it.mv && it.srcInd !== ind) throw new Error('retrait des groupes différent d\'un pays à l\'autre'); };
  const pendingCats = new Map();     // ei -> [[cat, bodies]]
  for (const [k, items] of finals) {
    const bar = k.indexOf('|');
    const ei = Number(k.slice(0, bar)), cat = k.slice(bar + 1);
    if (removed.has(ei)) continue;
    const en = S.entries[ei], info = en.cats[cat];
    if (items.length === 0) {
      if (info) { const x = lxEntryExtent(src, info.catEntry); out.push(lxRange(x.start, x.end, '')); }
      continue;
    }
    const bodies = items.map(bodyOf);
    wanted.lists.push({ camp, id: en.id, cat, count: items.length });
    if (info && info.groups) {
      const ind = lxIndentAt(src, info.groups.pos.start.offset);
      sameInd(items, ind);
      out.push(lxRange(info.groups.pos.start.offset, info.groups.pos.end.offset, lxGroupsText(ind, bodies)));
    } else if (info) {
      const c = lxIndentAt(src, info.catNode.pos.start.offset) + 1;
      sameInd(items, c);
      const at = lxCloseLine(src, info.catNode);
      appended.push(info.catNode);
      out.push(lxRange(at, at, lxTabs(c) + '["group"] = \n' + lxTabs(c) + lxGroupsText(c, bodies) + ', -- end of ["group"]\n'));
    } else {
      if (!pendingCats.has(ei)) pendingCats.set(ei, []);
      pendingCats.get(ei).push([cat, bodies, items]);
    }
  }
  for (const [ei, cats] of pendingCats) {
    const en = S.entries[ei];
    const c = lxIndentAt(src, en.ce.value.pos.start.offset) + 1;
    let text = '';
    for (const [cat, bodies, items] of cats) { sameInd(items, c + 1); text += lxCatText(c, cat, bodies); }
    const at = lxCloseLine(src, en.ce.value);
    appended.push(en.ce.value);
    out.push(lxRange(at, at, text));
  }
  for (const ei of removed) {
    const x = lxEntryExtent(src, S.entries[ei].ce);
    out.push(lxRange(x.start, x.end, ''));
    wanted.entries.push({ camp, id: S.entries[ei].id, exists: false });
  }
  // clés des entrées de pays : 1…m dans l'ordre
  let ord = 0;
  S.entries.forEach((en, ei) => {
    if (removed.has(ei)) return;
    ord++;
    const kv = en.ce.key && en.ce.key.kind === 'int' ? en.ce.key.value : null;
    if (kv === ord) return;
    const x = lxEntryExtent(src, en.ce);
    out.push({ pos: en.ce.keyPos, newValueStr: '[' + ord + ']' });
    if (x.digits) out.push(lxRange(x.digits.start, x.digits.end, String(ord)));
  });
  for (const ei of touched) if (!removed.has(ei)) wanted.entries.push({ camp, id: S.entries[ei].id, exists: true });
  // entrées neuves, à la fin
  if (fresh.length) {
    const ci = lxIndentAt(src, S.table.pos.start.offset) + 1;
    let text = '';
    fresh.forEach((ne, j) => {
      const cats = [];
      for (const [cat, items] of ne.cats) { sameInd(items, ci + 2); cats.push([cat, items.map(bodyOf)]); wanted.lists.push({ camp, id: ne.id, cat, count: items.length }); }
      text += lxNewEntryText(ci, ord + j + 1, ne.id, ne.name, cats);
      wanted.entries.push({ camp, id: ne.id, exists: true });
    });
    if (S.table.entries.length === 0) out.push(lxRange(S.table.pos.start.offset, S.table.pos.end.offset, '{\n' + text + lxTabs(ci - 1) + '}'));
    else { const at = lxCloseLine(src, S.table); appended.push(S.table); out.push(lxRange(at, at, text)); }
  }
  // la virgule qui manque au dernier champ d'une table qui reçoit une entrée ; si ce champ est lui-même retiré, celui d'avant garde la sienne
  for (const tb of appended) {
    const c = lxMissingComma(src, tb);
    if (c >= 0 && !out.some(p => p.pos.start.offset < c && p.pos.end.offset > c)) out.push(lxRange(c, c, ','));
  }
  wanted.camps.set(camp, ord + fresh.length);
  for (const p of out) outAll.push(p);
}

// Aucun recouvrement entre patches, et aucun point de départ commun avec une insertion (l'ordre d'application serait ambigu).
function lxCheckPatches(patches) {
  const asc = patches.slice().sort((a, b) => a.pos.start.offset - b.pos.start.offset || a.pos.end.offset - b.pos.end.offset);
  for (let i = 1; i < asc.length; i++) {
    const p = asc[i - 1], q = asc[i];
    if (p.pos.end.offset > q.pos.start.offset) throw new Error('patches qui se recouvrent');
    if (p.pos.start.offset === q.pos.start.offset && (p.pos.end.offset === p.pos.start.offset || q.pos.end.offset === q.pos.start.offset)) throw new Error('patches de même départ');
  }
}

// Contrôle d'après écriture, part pays et camp d'une unité : `u` l'unité avant (enregistrement du parcours), `u2` la même après, `wc`
// ce qu'attend `wanted.country` pour elle (ou undefined : elle n'a pas bougé). Rend le message d'erreur, ou null.
function lxVerifyUnitCountry(u, u2, wc) {
  if (u2.coalition !== (wc ? wc.camp : u.coalition)) return 'camp ' + u.name + ' (' + u.unitId + ')';
  if (u2.countryId !== (wc ? wc.id : u.countryId) || u2.country !== (wc ? wc.name : u.country) || u2.category !== (wc ? wc.category : u.category)) {
    return 'pays ' + u.name + ' (' + u.unitId + ')';
  }
  return null;
}

// Contrôle d'après écriture, part structure : `struct` rempli par lxWalkGroups sur le texte écrit ; `wanted` : camps (nombre d'entrées de
// pays, clés 1…m), entrées (présentes ou retirées) et listes (nombre de groupes de chaque table `group`, clés 1…m) attendus.
// Rend le message d'erreur, ou null.
function lxVerifyCountryStructure(wanted, struct) {
  for (const [camp, count] of wanted.camps) {
    const S = struct[camp];
    if (!S || S.entries.length !== count) return 'pays du camp ' + camp;
    for (let j = 0; j < S.entries.length; j++) {
      const k = S.entries[j].ce.key;
      if (!k || k.kind !== 'int' || k.value !== j + 1) return 'clés des pays du camp ' + camp;
    }
  }
  for (const x of wanted.entries) {
    const S = struct[x.camp];
    if (!S || S.entries.some(en => en.id === x.id) !== x.exists) return 'pays ' + x.id + ' du camp ' + x.camp;
  }
  for (const x of wanted.lists) {
    const S = struct[x.camp];
    const en = S && S.entries.find(e => e.id === x.id);
    const info = en && en.cats[x.cat];
    if (!info || !info.groups || info.groups.entries.length !== x.count) return 'groupes du pays ' + x.id + ' (' + x.cat + ')';
    for (let j = 0; j < info.groups.entries.length; j++) {
      const k = info.groups.entries[j].key;
      if (!k || k.kind !== 'int' || k.value !== j + 1) return 'clés des groupes du pays ' + x.id + ' (' + x.cat + ')';
    }
  }
  return null;
}
"""


def build_block():
    """Le texte du bloc, délimité par ses deux commentaires, avec un saut de ligne final."""
    return BLOCK_BEGIN + _JS + BLOCK_END + '\n'
