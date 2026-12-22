// Optional, single-user PostgreSQL engine used when server sockets are unavailable.
import {PGlite} from '@electric-sql/pglite';
import {createInterface} from 'node:readline';
import {readFile, writeFile} from 'node:fs/promises';

const db = await PGlite.create(process.argv[2], {
  parsers: {1082: x=>x, 1114:x=>x, 1184:x=>x, 20:Number, 1700:Number}
});
const send = data => console.log(JSON.stringify(data, (_,v) => typeof v === "bigint" ? Number(v) : v));
for await (const line of createInterface({input:process.stdin})) {
  try {
    const {command, sql, values, path} = JSON.parse(line);
    if (command === 'close') break;
    if (command === 'script') {
      await db.exec(sql);
      send({rows:[]});
    } else if (command === 'read') {
      await db.query(sql.replace("FROM STDIN", "FROM '/dev/blob'"), [], {blob:new Blob([await readFile(path)])});
      send({rows:[]});
    } else if (command === 'write') {
      const result = await db.query(sql.replace("TO STDOUT", "TO '/dev/blob'"));
      await writeFile(path, new Uint8Array(await result.blob.arrayBuffer()), {flag:'wx'});
      send({rows:[]});
    } else {
      send({rows:(await db.query(sql, values)).rows});
    }
  } catch(e) {send({error:e.message, code:e.code, detail:e.detail, line:e.where});}
}
await db.close();
