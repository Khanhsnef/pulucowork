import "dotenv/config";
import crypto from "crypto";
import express from "express";
import fs from "fs";
import os from "os";
import path from "path";
import sharp from "sharp";
import { Zalo, ThreadType } from "zca-js";

const PORT = Number(process.env.PORT || 3939);
const BRIDGE_SECRET = (process.env.BRIDGE_SECRET || "").trim();
const CREDENTIALS_PATH = path.resolve(process.env.CREDENTIALS_PATH || "./credentials.json");
const ZALO_CREDENTIALS_B64 = (process.env.ZALO_CREDENTIALS_B64 || "").trim();
const ENABLE_ZALO_AI_LISTENER = String(process.env.ENABLE_ZALO_AI_LISTENER || "false").toLowerCase() === "true";

const app = express();
app.use(express.json({ limit: "12mb" }));

let zaloApi = null;
let lastAuthError = null;
const discoveredGroups = new Map();

async function imageMetadataGetter(filePath) {
  const meta = await sharp(filePath).metadata();
  return {
    width: meta.width || 800,
    height: meta.height || 800,
    size: meta.size || fs.statSync(filePath).size,
  };
}

function requireBridgeAuth(req, res, next) {
  if (!BRIDGE_SECRET) {
    return res.status(500).json({ ok: false, error: "BRIDGE_SECRET is not configured on bridge server" });
  }
  const provided = String(req.header("X-Bridge-Secret") || "").trim();
  const a = Buffer.from(provided);
  const b = Buffer.from(BRIDGE_SECRET);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
    return res.status(401).json({ ok: false, error: "Unauthorized" });
  }
  next();
}

async function initZalo() {
  const zalo = new Zalo({
    selfListen: false,
    checkUpdate: false,
    imageMetadataGetter,
  });

  try {
    if (ZALO_CREDENTIALS_B64) {
      const decoded = Buffer.from(ZALO_CREDENTIALS_B64, "base64").toString("utf-8");
      const saved = JSON.parse(decoded);
      console.log("🔑 Logging in using ZALO_CREDENTIALS_B64 env var...");
      zaloApi = await zalo.login(saved);
    } else if (fs.existsSync(CREDENTIALS_PATH)) {
      const saved = JSON.parse(fs.readFileSync(CREDENTIALS_PATH, "utf-8"));
      console.log("🔑 Logging in using saved credentials...");
      zaloApi = await zalo.login(saved);
    } else {
      const qrFilePath = path.resolve("./qr.png");
      console.log("📱 No credentials.json found — scan QR code with your dedicated secondary Zalo account:");
      zaloApi = await zalo.loginQR(
        { qrPath: qrFilePath },
        async (event) => {
          if (event?.type === 0) {
            try {
              if (event.data?.image) {
                const b64 = String(event.data.image).replace(/^data:image\/\w+;base64,/, "");
                fs.writeFileSync(qrFilePath, Buffer.from(b64, "base64"));
              } else if (event.actions?.saveToFile) {
                await event.actions.saveToFile(qrFilePath);
              }
              console.log(`📷 QR saved to ${qrFilePath} — scan via Zalo mobile app.`);
            } catch (e) {
              console.error("⚠️ Failed to write QR file:", e);
            }
          } else if (event?.type === 1 && event.actions?.retry) {
            console.log("🔄 QR expired, regenerating...");
            event.actions.retry();
          } else if (event?.type === 2) {
            console.log(`📲 QR scanned by ${event.data?.display_name || "user"}, waiting for confirmation...`);
          } else if (event?.type === 4 && event.data) {
            fs.writeFileSync(CREDENTIALS_PATH, JSON.stringify(event.data, null, 2));
            console.log(`💾 Saved credentials to ${CREDENTIALS_PATH}`);
          }
        }
      );
      if (!fs.existsSync(CREDENTIALS_PATH) && typeof zaloApi?.getCookie === "function") {
        const ctx = zaloApi.getContext?.() || {};
        const creds = {
          cookie: zaloApi.getCookie(),
          imei: ctx.imei,
          userAgent: ctx.userAgent,
        };
        if (creds.cookie && creds.imei && creds.userAgent) {
          fs.writeFileSync(CREDENTIALS_PATH, JSON.stringify(creds, null, 2));
          console.log(`💾 Saved credentials to ${CREDENTIALS_PATH}`);
        }
      }
    }

    lastAuthError = null;
    console.log("✅ Zalo Pilot Bridge logged in and ready!");

    // Passive group discovery listener (catches Communities / newly active groups missed by getAllGroups)
    if (zaloApi?.listener) {
      try {
        zaloApi.listener.on("message", async (message) => {
          if (message?.type === ThreadType.Group && message?.threadId) {
            const gid = String(message.threadId);
            if (!discoveredGroups.has(gid)) {
              discoveredGroups.set(gid, { id: gid, name: null, totalMember: null, source: "listener" });
            }
          }
          if (!ENABLE_ZALO_AI_LISTENER || message?.isSelf || message?.type !== ThreadType.Group) return;
          // Future Phase 2: forward @mention driver questions to AI knowledge base
        });
        zaloApi.listener.start();
        console.log("👂 Passive Zalo group discovery listener started.");
      } catch (listenErr) {
        console.warn("⚠️ Listener start warning:", listenErr?.message || listenErr);
      }
    }
  } catch (err) {
    lastAuthError = String(err?.message || err);
    console.error("❌ Zalo login failed:", lastAuthError);
  }
}

app.get("/health", (req, res) => {
  res.json({
    ok: Boolean(zaloApi),
    service: "zalo-driver-bridge",
    authenticated: Boolean(zaloApi),
    discoveredCount: discoveredGroups.size,
    error: lastAuthError,
  });
});

app.get("/groups", requireBridgeAuth, async (req, res) => {
  if (!zaloApi) {
    return res.status(503).json({ ok: false, error: lastAuthError || "Zalo session not ready" });
  }
  try {
    const merged = new Map();

    // 1. Standard synced groups
    const allGroups = await zaloApi.getAllGroups();
    const gridVerMap = allGroups?.gridVerMap || {};
    const syncIds = allGroups?.allGroupId || Object.keys(gridVerMap);
    for (const id of syncIds) {
      merged.set(String(id), { id: String(id), name: null, totalMember: null, pendingInvite: false });
    }

    // 2. Pending group invitations (Invite Box)
    if (typeof zaloApi.getGroupInviteBoxList === "function") {
      try {
        const invRes = await zaloApi.getGroupInviteBoxList({ page: 1, invPerPage: 50, mpage: 1, mcount: 10 });
        for (const inv of invRes?.invitations || []) {
          const g = inv?.groupInfo || {};
          const gid = String(g.groupId || g.id || "");
          if (!gid) continue;
          const prev = merged.get(gid);
          merged.set(gid, {
            id: gid,
            name: g.name || prev?.name || null,
            totalMember: g.totalMember || prev?.totalMember || null,
            pendingInvite: !prev,
          });
        }
      } catch (invErr) {
        console.warn("⚠️ getGroupInviteBoxList warning:", invErr?.message || invErr);
      }
    }

    // 3. Groups/Communities caught by passive message listener
    for (const [gid, item] of discoveredGroups.entries()) {
      if (!merged.has(gid)) {
        merged.set(gid, { id: gid, name: item.name, totalMember: item.totalMember, pendingInvite: false });
      }
    }

    // 4. Fetch missing group names/member counts via getGroupInfo
    const needInfoIds = Array.from(merged.values())
      .filter((g) => !g.name)
      .map((g) => g.id);
    if (needInfoIds.length && typeof zaloApi.getGroupInfo === "function") {
      try {
        const infoRes = await zaloApi.getGroupInfo(needInfoIds.slice(0, 50));
        const detailsMap = infoRes?.gridInfoMap || {};
        for (const gid of needInfoIds) {
          const info = detailsMap[gid];
          if (info && merged.has(gid)) {
            const cur = merged.get(gid);
            merged.set(gid, {
              ...cur,
              name: info.name || cur.name,
              totalMember: info.totalMember || cur.totalMember,
            });
          }
        }
      } catch {
        // ignore metadata fetch failure
      }
    }

    const groups = Array.from(merged.values()).map((g) => ({
      ...g,
      name: g.name || `Zalo Group ${g.id}`,
    }));

    res.json({ ok: true, count: groups.length, groups });
  } catch (err) {
    res.status(500).json({ ok: false, error: String(err?.message || err) });
  }
});

app.post("/resolve-link", requireBridgeAuth, async (req, res) => {
  if (!zaloApi) {
    return res.status(503).json({ ok: false, error: lastAuthError || "Zalo session not ready" });
  }
  const link = String(req.body?.link || "").trim();
  if (!link) {
    return res.status(400).json({ ok: false, error: "link is required" });
  }
  try {
    if (typeof zaloApi.getGroupLinkInfo !== "function") {
      return res.status(501).json({ ok: false, error: "getGroupLinkInfo not supported in zca-js" });
    }
    const info = await zaloApi.getGroupLinkInfo({ link });
    if (!info?.groupId) {
      return res.status(404).json({ ok: false, error: "Không lấy được groupId từ link này." });
    }
    discoveredGroups.set(String(info.groupId), {
      id: String(info.groupId),
      name: info.name || null,
      totalMember: info.totalMember || null,
      source: "link",
    });
    res.json({
      ok: true,
      groupId: String(info.groupId),
      name: info.name || `Zalo Group ${info.groupId}`,
      totalMember: info.totalMember || null,
      type: info.type ?? null,
    });
  } catch (err) {
    res.status(500).json({ ok: false, error: String(err?.message || err) });
  }
});

app.post("/send", requireBridgeAuth, async (req, res) => {
  if (!zaloApi) {
    return res.status(503).json({ ok: false, error: lastAuthError || "Zalo session not ready" });
  }
  const { threadId, text = "", imageBase64 = null, imageMime = "image/jpeg", mentionAll = false } = req.body || {};
  if (!threadId) {
    return res.status(400).json({ ok: false, error: "threadId is required" });
  }
  if (!text && !imageBase64) {
    return res.status(400).json({ ok: false, error: "text or imageBase64 is required" });
  }

  let tempFile = null;
  try {
    const msgObj = { msg: String(text || "") };
    if (mentionAll) {
      msgObj.mentions = [{ pos: 0, uid: "-1", len: 0 }];
    }

    if (imageBase64) {
      const ext = imageMime.includes("png") ? ".png" : imageMime.includes("webp") ? ".webp" : ".jpg";
      tempFile = path.join(os.tmpdir(), `zalo_img_${Date.now()}_${Math.random().toString(36).slice(2, 7)}${ext}`);
      fs.writeFileSync(tempFile, Buffer.from(imageBase64, "base64"));
      msgObj.attachments = [tempFile];
    }

    const result = await zaloApi.sendMessage(msgObj, String(threadId), ThreadType.Group);
    res.json({ ok: true, result });
  } catch (err) {
    res.status(500).json({ ok: false, error: String(err?.message || err) });
  } finally {
    if (tempFile && fs.existsSync(tempFile)) {
      try {
        fs.unlinkSync(tempFile);
      } catch {
        // ignore cleanup errors
      }
    }
  }
});

app.listen(PORT, () => {
  console.log(`🚀 zalo-driver-bridge listening on http://localhost:${PORT}`);
  initZalo();
});
