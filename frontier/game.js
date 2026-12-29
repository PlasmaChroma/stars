"use strict";
const $ = id => document.getElementById(id);
const canvas = $("space"), ctx = canvas.getContext("2d");
const palette = ["#63f6db","#ff856f","#bc9aff","#ffd17a"];
const params = new URLSearchParams(location.hash.slice(1));
let key = params.get("key") || params.get("join");
let game, source, target, focus, drag, busy = false, received;
let width, height, scale, zoom, cx, cy, background, painted;
let noticeUntil = 0, sequence = 0, applied = 0;
const color = p => palette[p.owner] || "#99b8cd";
const world = id => game.worlds[id];
const stamp = seconds => [Math.floor(seconds/60),Math.floor(seconds%60)]
    .map(n => String(n).padStart(2,"0")).join(":");

function message(text) {
    $("toast").textContent = text;
    noticeUntil = performance.now() + 3000;
}

async function command(action, args = {}) {
    if (busy) {
        if (action !== "state") message("Waiting for server. Try again.");
        return;
    }
    const request = ++sequence;
    busy = action !== "state";
    try {
        const response = await fetch("/command", {
            method:"POST", headers:{"X-Key":key}, body:JSON.stringify({action,...args}),
            signal:AbortSignal.timeout(3500)
        });
        const data = await response.json();
        if (data.error) {
            message(data.error);
            return;
        }
        if (request < applied) return;
        applied = request;
        const first = !game;
        const rematch = game?.phase === "over" && data.phase !== "over";
        game = data;
        received = performance.now();
        if (first) {
            key = data.key;
            history.replaceState(null,"","#key=" + key);
            document.documentElement.style.setProperty("--accent",palette[game.seat]);
            resize();
        }
        if (first || rematch) select(game.homes[game.seat]);
        if (["send","survey","haul","settle","route"].includes(action)) {
            if (args.source===source && args.target===target) preview = false;
            message(action==="route" ? "Supply route set" : "Fleet dispatched");
        }
        if (action === "race") $("people").close();
        if (action === "design") $("blueprint").close();
        update();
    } catch (error) {
        message("Connection lost. Check the Frontier server.");
        console.error(error);
    } finally {
        if (action !== "state") busy = false;
    }
}

let transferring = false, preview = false;
function select(id, targeting = false) {
    targeting ||= transferring;
    transferring = false;
    focus = id;
    if (world(id).owner === game.seat && !targeting) {
        source = id;
        target = null;
    } else {
        target = id===source ? null : id;
    }
    preview = target != null;
    update();
}

function line(parent, left, right, tint) {
    const row = document.createElement("div");
    row.className = "line";
    row.style.color = tint;
    row.textContent = left;
    const value = document.createElement("span");
    value.textContent = right;
    row.append(value);
    parent.append(row);
    return row;
}

const researchButtons = document.querySelectorAll("[data-field]");
const materials = ["Ironium", "Boranium", "Germanium"];
const mineralColors = ["#70c2ff","#83e887","#ffcf70"];
const buildings = {mine:"Mine",factory:"Factory",defense:"SDI"};
$("yard").onclick = () => { $("works").showModal(); update(); };
$("done").onclick = () => $("works").close();
const buildButtons = document.querySelectorAll("[data-build]");
for (const button of buildButtons) {
    if (button.closest("#quickBuild")) {
        const count = document.createElement("span"), bar = document.createElement("span");
        count.className = "built";
        bar.className = "capacity";
        button.append(count,bar);
    }
    button.onclick = () => command("build",{source:focus,target:button.dataset.build});
}

function buildControls(p, live) {
    const idle = [];
    for (const button of buildButtons) {
        const item = button.dataset.build, cost = game.builds[item];
        const limit = item==="defense" ? 10 : p.operators;
        const active = Math.min(p[item],item==="defense" ? (p.defenseCrews ?? 10) : limit);
        const queued = p.queue.filter(x=>x===item).length;
        const full = p[item]+queued>=limit;
        const price = cost[3]+" work"+(item==="mine" ? "" : item==="factory" ? " · 4 Ge" : " · 5 each");
        button.disabled = !live || p.queue.length>=20 || full;
        const count = button.querySelector(".built");
        if (!count) {
            button.textContent = buildings[item]+" ("+p[item]+")\n"+price;
            continue;
        }
        const name = button.querySelector("span").textContent;
        const reason = !live ? "Match inactive" : full ? "At capacity" :
            p.queue.length>=20 ? "Queue full" : "Queue one";
        button.title = name+" · "+active+" active · "+queued+" queued · "+price+" · "+reason;
        button.setAttribute("aria-label",name+", "+p[item]+" built of "+limit+", "+queued+" queued. "+reason);
        count.textContent = p[item]+"/"+limit+(queued ? " +"+queued : "");
        button.style.setProperty("--active",100*active/limit+"%");
        button.style.setProperty("--built",100*Math.min(1,p[item]/limit)+"%");
        button.style.setProperty("--reserved",100*Math.min(1,(p[item]+queued)/limit)+"%");
        if (active<p[item]) idle.push(name+" "+(p[item]-active));
    }
    $("idle").textContent = idle.length ? "Unstaffed · "+idle.join(" · ") : "";
}

function production(p, live) {
    const own = game.seat === p.owner;
    $("yard").hidden = false;
    buildControls(p, live && own);
    const job = p.queue[0] || "ship", costs = game.builds[job];
    const shortage = materials.filter((_,i)=>p.minerals[i]<costs[i] && (job!=="ship" || p.minerals[i]<.01));
    $("yard").textContent = "Production · "+(own ? (shortage.length ? "Low "+shortage.join(", ") :
        p.queue.length ? p.queue.length+" queued" : "Ships") : "Survey");
    if (!$("works").open) return;
    $("site").textContent = p.name+" · "+p.defense+" SDI";
    $("deposits").replaceChildren();
    materials.forEach((name,i)=>{
        const rate = p.yieldRates ? "+"+p.yieldRates[i].toFixed(2)+"/s" : "Idle";
        line($("deposits"),name+"  "+p.concentration[i]+"%",Math.floor(p.minerals[i])+" kt   "+rate,
             mineralColors[i]);
    });
    const workRate = p.workRate ?? p.shipRate * game.builds.ship[3];
    $("shipWork").textContent = game.builds.ship[3];
    $("labor").textContent = workRate ? workRate.toFixed(2)+" work/s · Staff for "+p.operators+
        " mines and "+p.operators+" factories, "+(p.defenseCrews ?? 10)+" defenses" : "No active industry";
    $("current").textContent = !p.shipRate ? "Inactive" : shortage.length ? "Waiting for "+shortage.join(", ") :
        job==="ship" ? "Building ships as minerals allow" :
        buildings[job]+" · "+stamp(Math.ceil((costs[3]-p.work)/(workRate*game.pace)))+" remaining";
    $("work").hidden = !p.queue.length;
    $("work").max = costs[3];
    $("work").value = p.work;
    const jobs = $("jobs"), signature = [p.id,p.revision,own,live,...p.queue].join();
    if (jobs.dataset.signature !== signature) {
        jobs.dataset.signature = signature;
        jobs.replaceChildren(...p.queue.map((item,i)=>{
            const button = document.createElement("button");
            button.disabled = !live || !own;
            button.textContent = (i+1)+". "+buildings[item]+"   ×";
            button.onclick = () => command("cancel",{source:p.id,target:i,share:p.revision});
            return button;
        }));
    }
}

// Keep a common 0–100 scale across worlds. Stocks change every tick,
// independently of the deposit concentrations.
function surveyRow(parent, name) {
    const row = document.createElement("div");
    row.className = "survey-row";
    const label = document.createElement("span"), track = document.createElement("span");
    const value = document.createElement("b"), stock = document.createElement("span");
    label.textContent = name;
    track.className = "track";
    stock.className = "stock";
    row.append(label,track,value,stock);
    $(parent).append(row);
    return {row,track,value,stock};
}

const conditions = ["Gravity","Temperature","Radiation"].map(name=>surveyRow("environment",name));
const deposits = materials.map((name,i)=>{
    const entry = surveyRow("grades",name);
    entry.row.style.setProperty("--bar",mineralColors[i]);
    return entry;
});

function surveyPanel(p, owned) {
    $("survey").hidden = p.unknown || p.habitat == null;
    if ($("survey").hidden) return;
    const hasAxes = Boolean(game.race && p.env);
    $("conditions").classList.toggle("simple",!hasAxes);
    $("conditions").querySelector("summary").tabIndex = hasAxes ? 0 : -1;
    $("environment").hidden = !hasAxes;
    $("fitValue").textContent = p.habitat+"%";
    $("fitBar").style.setProperty("--amount",p.habitat+"%");
    $("conditions").style.setProperty("--bar",p.habitat>=70 ? "#63ebce" :
        p.habitat>=40 ? "#ffca72" : "#ff877b");
    if (hasAxes) conditions.forEach(({row,track,value},i)=>{
        const actual = p.env[i], ideal = game.race.ideal[i];
        row.title = row.firstChild.textContent+" · Planet "+actual+" / Race ideal "+ideal;
        track.style.setProperty("--amount",actual+"%");
        track.style.setProperty("--ideal",ideal+"%");
        value.textContent = actual;
        value.setAttribute("aria-label","Planet "+actual+", race ideal "+ideal);
    });
    $("seams").hidden = !p.concentration;
    if (!p.concentration) return;
    const stocked = owned && p.minerals;
    $("stockLabel").textContent = stocked ? "On hand" : "Stock";
    deposits.forEach(({row,track,value,stock},i)=>{
        const grade = p.concentration[i]+"%";
        track.style.setProperty("--amount",grade);
        value.textContent = grade;
        stock.textContent = stocked ? Math.floor(p.minerals[i]).toLocaleString()+" kt" : "—";
        row.title = materials[i]+" · "+grade+" concentration"+
            (stocked && p.yieldRates ? " · Mining "+p.yieldRates[i].toFixed(2)+" kt/s" : "");
    });
}

function economy(p, live) {
    $("empire").hidden = false;
    const seat = game.seat;
    const points = Math.floor(game.science[seat]);
    $("empire").textContent = "Empire · " + points + " RP";
    if (!game.race || p.owner===seat) {
        $("colony").hidden = false;
        const limit = p.habitat + 15 * (game.tech[p.owner]?.biology || 0);
        $("population").textContent = Math.floor(p.population)+"M / "+limit+"M people";
        $("growth").max = limit;
        $("growth").value = p.population;
        $("policy").hidden = p.owner !== seat;
        $("policy").disabled = !live;
        if ($("policy").value !== p.policy) $("policy").value = p.policy;
        $("production").textContent = p.owner < 0 ? "Independent settlement" :
            rates(p);
    }
    if (!$("council").open) return;
    const owned = game.worlds.filter(w=>w.owner===seat);
    const total = key => owned.reduce((sum,w)=>sum+w[key],0);
    $("summary").textContent = game.houses[seat]+" · "+Math.floor(total("population"))+"M people · "+points+" RP";
    $("income").textContent = rates({shipRate:total("shipRate"),oreRate:total("oreRate"),scienceRate:total("scienceRate")});
    for (const button of researchButtons) {
        const level = game.tech[seat][button.dataset.field], cost = game.costs[level];
        button.disabled = !live || !cost || points < cost;
        button.textContent = cost ? "Level "+(level+1)+" · "+cost+" RP" : "Level "+level+" complete";
    }
    const key = $("sort").value;
    owned.sort((a,b)=>b[key]-a[key] || a.id-b.id);
    const roster = $("roster");
    // Keep buttons stable under the pointer while production updates.
    if (roster.dataset.ids !== owned.map(w=>w.id).join()) {
        roster.dataset.ids = owned.map(w=>w.id).join();
        roster.replaceChildren(...owned.map(w=>{
            const row = document.createElement("button");
            row.onclick = () => { $("council").close(); center(w.id); };
            row.append(document.createElement("b"),document.createElement("span"),document.createElement("output"));
            return row;
        }));
    }
    owned.forEach((w,i)=>{
        const cells = roster.children[i].children;
        cells[0].textContent = w.name;
        cells[1].textContent = w.policy;
        cells[2].textContent = key==="population" ? Math.floor(w.population)+"M" : w[key].toFixed(2)+"/s";
    });
}

function rates(p) {
    return p.shipRate.toFixed(2)+" ship cap · "+p.oreRate.toFixed(2)+" ore · "+p.scienceRate.toFixed(2)+" RP / s";
}

$("empire").onclick = () => { $("council").showModal(); update(); };
$("back").onclick = () => $("council").close();
$("sort").onchange = update;
$("policy").onchange = e => command("policy",{source:focus,target:e.target.value});
for (const button of researchButtons) {
    button.onclick = () => command("research",{target:button.dataset.field});
}

function updateScore() {
    const {seat,worlds,houses,winner} = game;
    $("objective").textContent = winner == null ? "Hold all four capitals to win." :
        houses[winner]+" controls all four capitals.";
    $("visibility").hidden = !game.race;
    $("houses").replaceChildren();
    houses.forEach((house,i) => {
        const owned = worlds.filter(p => p.owner === i);
        const tag = i === seat ? "YOU" : i < game.humans ? "P"+(i+1) : "AI";
        const row = $("houses").insertRow();
        row.style.color = palette[i];
        row.insertCell().textContent = house+" / "+tag;
        row.insertCell().textContent = owned.length;
        row.insertCell().textContent = owned.filter(p=>p.capital).length;
    });
}

$("score").onclick = () => {
    updateScore();
    $("standings").showModal();
};

function update() {
    const {seat,phase,stock,houses} = game;
    const live = phase === "live", lobby = phase === "lobby";
    $("start").hidden = seat !== 0;
    $("start").textContent = {lobby:"Start match",paused:"Resume",live:"Pause",over:"Rematch"}[phase];
    $("invite").hidden = seat !== 0 || !lobby;
    $("pace").hidden = !game.pace;
    $("pace").disabled = seat !== 0 || phase === "over";
    if (game.pace) $("pace").value = String(game.pace);
    $("clock").textContent = phase.toUpperCase() + " " + stamp(game.time);
    $("save").textContent = game.saveError ? "SAVE FAILED" :
        game.saved == null ? "" : "Saved " + stamp(game.saved);
    $("ore").textContent = "◆ " + Math.floor(stock[seat]) + " ORE";
    const p = world(focus), a = world(source), b = world(target);
    const owned = p.owner === seat;
    $("installations").hidden = !owned || !game.builds;
    surveyPanel(p, owned);
    if (game.tech) economy(p, live);
    if (game.builds && (!game.race || owned)) production(p, live);
    else if (game.race) {
        $("yard").hidden = true;
        $("works").close();
    }
    $("name").textContent = p.name;
    $("owner").style.color = color(p);
    $("owner").textContent = (houses[p.owner] || "Independent") + (p.capital ? " • Capital" : "");
    $("stats").innerHTML = `<span><b>${Math.floor(p.ships)}</b>Ships</span><span><b>+${p.ore}</b>Base ore</span><span><b>${p.level}/2</b>Forges</span>`;
    if (owned && game.race) $("stats").insertAdjacentHTML("beforeend",
        `<span title="Fuel capacity 200"><b>${Math.floor(p.fuel)}</b>Fuel</span>`);
    $("forge").disabled = !live || !owned || p.level === 2 || stock[seat] < game.price;
    $("forge").textContent = p.level === 2 ? "Fully upgraded" : "Build forge  ·  30 ore";
    $("forge").title = "Adds 2.25 base work/s";
    const rally = world(game.rally[seat]);
    $("rally").disabled = !live || !owned;
    $("rally").textContent = rally === p ? "Cancel rally" : "Rally here";
    $("rally").title = "Every 12s colonies with 12+ ships send half here. Capitals stay on guard.";
    $("supply").textContent = rally ? "Rally → "+rally.name+" · "+Math.ceil((game.supply-game.time)/(game.pace || 1))+"s" : "";
    if (painted !== p.id + color(p)) portrait(p);
    const share = Number($("share").value);
    const count = Math.min(Math.floor(a.ships)-1,Math.floor(a.ships*share/100));
    $("percent").textContent = share + "%";
    const valid = a.owner === seat;
    $("route").textContent = !valid ? "Select a world you control." :
        a.name + " → " + (b ? b.name : "Choose a destination");
    $("send").disabled = !live || !valid || count < 1 || !b;
    const distance = b && Math.hypot(b.x-a.x,b.y-a.y);
    if (valid && b && a.warp) $("route").textContent += " · "+Math.round(distance)+" ly · Warp "+a.warp;
    const eta = b && Math.ceil(distance/(a.speed ?? (24+6*a.level))/(game.pace || 1));
    $("send").textContent = b && valid ? `Launch ${Math.max(0,count)} ships  ·  ${stamp(eta)}` : "Launch fleet";
    if (game.race) expeditionPanel(a,b,p,live);
    $("score").hidden = false;
    if ($("standings").open) updateScore();
    $("feed").replaceChildren();
    for (const [time,i,id] of game.events) {
        line($("feed"), stamp(time)+"  "+houses[i], world(id).name,palette[i]).onclick = () => center(id);
    }
    if (performance.now() > noticeUntil) {
        $("toast").textContent = {
            lobby:game.race ? "Choose your race before launch" : seat === 0 ? "Invite friends or start solo against AI" : "Waiting for the host to start",
            live:game.race && game.time < 9 ? "Select a dim star to scout, or a bright world to settle" : game.time < 9 ? "Select a target, then launch. Shift-click to reinforce." : "",
            paused:"Simulation paused",
            over:houses[game.winner]+" controls all capitals"
        }[phase];
    }
}

// Seeded background and planet textures stay fixed as ships move.
function random(seed) {
    return () => ((seed = Math.imul(1664525,seed)+1013904223 >>> 0) / 4294967296);
}

function glow(c,x,y,r,tint) {
    const g = c.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,tint);
    g.addColorStop(1,tint.slice(0,7)+"00");
    c.fillStyle = g;
    c.fillRect(x-r,y-r,r*2,r*2);
}

function portrait(p) {
    painted = p.id + color(p);
    const c = $("planet").getContext("2d"), rand = random(p.id+7);
    c.canvas.width = c.canvas.height = 180;
    glow(c,90,90,90,color(p)+"aa");
    c.save();
    c.translate(90,90);
    c.rotate(-.32);
    c.beginPath();
    c.arc(0,0,70,0,Math.PI*2);
    c.clip();
    c.fillStyle = color(p);
    c.fillRect(-70,-70,140,140);
    for (let i=0; i<260; i++) {
        c.strokeStyle = rand()>.4 ? "#08193620" : "#ffffff28";
        c.lineWidth = rand()*8;
        const y = rand()*150-75;
        c.beginPath();
        c.moveTo(-75,y);
        c.quadraticCurveTo(rand()*80-40,y+rand()*36,75,y);
        c.stroke();
    }
    const g = c.createRadialGradient(-42,-42,4,-26,-28,95);
    g.addColorStop(0,"#ffffff77");
    g.addColorStop(.45,"#07101f22");
    g.addColorStop(.86,"#030916f8");
    g.addColorStop(1,"#10213a");
    c.fillStyle = g;
    c.fillRect(-70,-70,140,140);
    c.restore();
}

function resize() {
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    const ratio = devicePixelRatio;
    canvas.width = width*ratio;
    canvas.height = height*ratio;
    ctx.setTransform(ratio,0,0,ratio,0,0);
    background = document.createElement("canvas");
    background.width = width;
    background.height = height;
    const c = background.getContext("2d"), rand = random(27);
    c.fillStyle = "#040914";
    c.fillRect(0,0,width,height);
    for (let i=0;i<350;i++) {
        const x = rand()*width;
        const y = height*(.76-.58*x/width + .16*Math.sin(x/170)+rand()*.32-.16);
        glow(c,x,y,rand()*200+10, i%3 ? "#14698a0b" : "#7848bc12");
    }
    for (let i=0;i<width*height/420;i++) {
        c.fillStyle = "rgba(188,218,255,"+rand()*.62+")";
        c.fillRect(rand()*width,rand()*height,rand()*1.6,1);
    }
    if (game) fit();
}

function fit() {
    const xs = game.worlds.map(p=>p.x), ys = game.worlds.map(p=>p.y);
    cx = (Math.min(...xs)+Math.max(...xs))/2;
    cy = (Math.min(...ys)+Math.max(...ys))/2;
    scale = Math.min((width-110)/(Math.max(...xs)-Math.min(...xs)),
                     (height-150)/(Math.max(...ys)-Math.min(...ys)));
    zoom = Math.max(.05,scale);
}

function center(id) {
    cx = world(id).x;
    cy = world(id).y;
    zoom = scale*2.5;
    select(id);
}
const screenX = p => width/2+(p.x-cx)*zoom;
const screenY = p => height/2-(p.y-cy)*zoom;
function magnify(factor,x=width/2,y=height/2) {
    const old = zoom;
    zoom = Math.max(scale*.65,Math.min(scale*8,zoom*factor));
    cx += (x-width/2)*(1/old-1/zoom);
    cy -= (y-height/2)*(1/old-1/zoom);
}

function path(a,b,tint) {
    ctx.strokeStyle = tint;
    ctx.beginPath();
    ctx.moveTo(screenX(a),screenY(a));
    ctx.lineTo(screenX(b),screenY(b));
    ctx.stroke();
}
function ring(x,y,r,tint) {
    ctx.strokeStyle = tint;
    ctx.beginPath();
    ctx.arc(x,y,r,0,Math.PI*2);
    ctx.stroke();
}

// Fill the union once so overlapping scanners never wash out the starfield.
const coverage = document.createElement("canvas");
let coverageKey;
function drawCoverage() {
    const beacons = new Set(game.beacons);
    const scans = game.worlds.filter(p=>p.owner===game.seat || beacons.has(p.id));
    const key = [canvas.width,canvas.height,width,height,cx,cy,zoom,game.scan,game.beaconRadius,
        ...scans.map(p=>beacons.has(p.id) ? -p.id-1 : p.id)].join();
    if (key !== coverageKey) {
        coverageKey = key;
        coverage.width = canvas.width;
        coverage.height = canvas.height;
        const c = coverage.getContext("2d");
        c.setTransform(ctx.getTransform());
        const area = new Path2D();
        for (const p of scans) {
            const r = (beacons.has(p.id) ? game.beaconRadius : game.scan)*zoom;
            const x = screenX(p), y = screenY(p);
            area.moveTo(x+r,y);
            area.arc(x,y,r,0,2*Math.PI);
        }
        c.shadowColor = "#44dbca45";
        c.shadowBlur = 12*devicePixelRatio;
        c.fillStyle = "#27b9b52b";
        c.fill(area);
    }
    ctx.drawImage(coverage,0,0,width,height);
    const selected = world(focus);
    if (selected && (selected.owner===game.seat || beacons.has(focus))) {
        const radius = beacons.has(focus) ? game.beaconRadius : game.scan;
        ring(screenX(selected),screenY(selected),radius*zoom,"#81eee637");
    }
}

function draw(now) {
    requestAnimationFrame(draw);
    if (!game) return;
    ctx.drawImage(background,0,0);
    const time = game.time + (game.phase==="live" ? Math.min(.35,(now-received)/1000)*(game.pace || 1) : 0);
    if (game.race) drawCoverage();
    ctx.setLineDash([4,5]);
    // Use the same position for the course and the hull, including during zoom.
    const positions = game.fleets.map(f=>{
        const a = world(f.source), b = world(f.target);
        const t = f.end<=f.start ? 1 : Math.max(0, Math.min(1,(time-f.start)/(f.end-f.start)));
        const point = {x:a.x+(b.x-a.x)*t, y:a.y+(b.y-a.y)*t};
        if (t<1) path(point,b,color(f)+"70");
        return point;
    });
    if (preview && world(target) && world(source).owner===game.seat) {
        path(world(source),world(target),"#fff5b7");
    }
    ctx.setLineDash([]);
    const labels = [];
    for (const p of game.worlds) {
        const x = screenX(p), y = screenY(p);
        if (x < -70 || y < -40 || x > width+70 || y > height+40) continue;
        const selected = p.id===focus || p.id===source;
        const tint = color(p), owned = p.owner>=0;
        const radius = p.unknown ? 2 : p.capital ? 7 : owned ? 4.5 : 1.4+p.ore*.52;
        if (!p.unknown) glow(ctx,x,y,radius*5,tint+(owned?"aa":"58"));
        ctx.fillStyle = owned ? tint : p.unknown ? "#60748c" : "#ddf7ff";
        ctx.beginPath();
        ctx.arc(x,y,radius,0,Math.PI*2);
        ctx.fill();
        if (p.capital) {
            ring(x,y,11,tint);
            ctx.fillStyle = "#ffffff";
            ctx.fillRect(x-1,y-1,2,2);
        }
        if (p.id===game.rally[game.seat]) {
            ctx.strokeStyle = tint;
            ctx.strokeRect(x-10,y-10,20,20);
        }
        if (selected) ring(x,y,15+Math.sin(now/260)*1.4,p.id===source?palette[game.seat]:"#ffe89d");
        if (selected || p.capital || zoom>scale*1.85 || owned) {
            const label = (selected || p.capital || zoom>scale*1.85 ? p.name+"  " : "") + (p.unknown ? "?" : Math.floor(p.ships));
            ctx.font = "bold 12px system-ui";
            ctx.textAlign = "center";
            const half = ctx.measureText(label).width / 2 + 3;
            let yText = y+27;
            const overlaps = () => labels.some(box=>Math.abs(box.x-x)<box.half+half && Math.abs(box.y-yText)<15);
            if (overlaps()) yText = y-19;
            if (overlaps() && !selected) continue;
            labels.push({x,y:yText,half});
            ctx.lineWidth = 3;
            ctx.strokeStyle = "#06101e";
            ctx.strokeText(label,x,yText);
            ctx.lineWidth = 1;
            ctx.fillStyle = selected ? "white" : tint;
            ctx.fillText(label,x,yText);
        }
    }
    for (const c of game.contacts || []) {
        const x = screenX(c), y = screenY(c);
        ring(x,y,6,color(c));
        ctx.fillStyle = color(c);
        ctx.fillRect(x-2,y-2,4,4);
        ctx.font = "11px monospace";
        ctx.fillText(c.ships,x+12,y-7);
    }
    for (const [i,f] of game.fleets.entries()) {
        const a = world(f.source), b = world(f.target);
        ctx.save();
        ctx.translate(screenX(positions[i]),screenY(positions[i]));
        ctx.rotate(Math.atan2(a.y-b.y,b.x-a.x));
        glow(ctx,-6,0,13,color(f));
        ctx.fillStyle = color(f);
        ctx.beginPath();
        ctx.moveTo(8,0);
        ctx.lineTo(-6,-5);
        ctx.lineTo(-3,0);
        ctx.lineTo(-6,5);
        ctx.fill();
        ctx.restore();
    }
}


function nearest(x,y) {
    let best, limit = 16;
    for (const p of game.worlds) {
        const d = Math.hypot(x-screenX(p),y-screenY(p));
        if (d < limit) { best = p; limit = d; }
    }
    return best;
}
canvas.onpointerdown = e => {
    canvas.setPointerCapture(e.pointerId);
    drag = {x:e.offsetX,y:e.offsetY,cx,cy};
};
canvas.onpointermove = e => {
    if (!game) return;
    const x=e.offsetX, y=e.offsetY;
    const p = !drag && nearest(x,y);
    $("tip").textContent = p?.unknown ? p.name+" · Uncharted" : p ? p.name+" · "+Math.floor(p.ships)+" ships · "+(game.builds ? p.defense+" SDI" : p.ore+" ore") : "";
    $("tip").style.left = Math.max(0,Math.min(width-260,x+14))+"px";
    $("tip").style.top = Math.max(0,y-44)+"px";
    if (drag) {
        cx = drag.cx - (x-drag.x)/zoom;
        cy = drag.cy + (y-drag.y)/zoom;
    }
};
canvas.onpointerup = e => {
    if (game && drag && Math.hypot(e.offsetX-drag.x,e.offsetY-drag.y)<5) {
        const p = nearest(e.offsetX,e.offsetY);
        if (p) {
            select(p.id, e.shiftKey);
        }
    }
    drag = null;
};
canvas.onpointercancel = () => drag=null;
canvas.onpointerleave = () => $("tip").textContent="";
canvas.onwheel = e => {e.preventDefault(); magnify(Math.exp(-e.deltaY*.001),e.offsetX,e.offsetY);};
$("fit").onclick = fit;
$("home").onclick = () => center(game.homes[game.seat]);
$("plus").onclick = () => magnify(1.4);
$("minus").onclick = () => magnify(1/1.4);
$("share").oninput = update;
$("send").onclick = () => {
    const action = game.race ? $("mission").value : "send";
    command(action,{source,target,share:action==="send" ? Number($("share").value) : $("cargo").value});
};
$("rally").onclick = () => command("rally",{source:focus});
$("forge").onclick = () => command("forge",{source:focus});
$("pace").onchange = () => command("pace",{target:Number($("pace").value)});
$("start").onclick = () => command({lobby:"start",over:"reset"}[game.phase] || "pause");
$("invite").onclick = () => {
    $("url").value = location.origin+"/#join="+game.invite;
    $("local").textContent = location.hostname==="127.0.0.1" ? "Local only. For LAN play launch with --bind and your LAN address." : "";
    $("link").showModal();
    $("url").select();
};
$("copy").onclick = async () => {
    $("url").select();
    try {await navigator.clipboard.writeText($("url").value);}
    catch {document.execCommand("copy");}
};
$("close").onclick = () => $("link").close();
window.onresize = resize;
requestAnimationFrame(draw);
if (key) {
    command(params.has("join")?"join":"state").then(() => {
        if (game) setInterval(()=>command("state"),300);
    });
} else message("Open the private link from the server terminal.");

const axes = ["gravity","heat","radiation"];
const slots = ["hull","weapon","screen","stance"];
for (const id of axes) {
    $(id).oninput = () => $(id).nextElementSibling.value = $(id).value;
}
$("profile").onclick = () => {
    axes.forEach((id,i)=> {
        $(id).value = game.race.ideal[i];
        $(id).oninput();
    });
    $("trait").value = game.race.trait;
    $("people").showModal();
};
$("adopt").onclick = () => command("race",{target:{
    ideal:axes.map(id=>Number($(id).value)),trait:$("trait").value
}});
function schematic() {
    const heavy = $("hull").value==="cruiser";
    $("bubble").style.visibility = $("screen").value==="shield" ? "visible" : "hidden";
    $("wing").style.strokeWidth = heavy ? 4 : 1;
    $("wing").setAttribute("transform",heavy ? "" : "translate(40 21.6) scale(.75 .6)");
    $("guns").style.strokeDasharray = $("weapon").value==="laser" ? "none" : "10 5";
    $("designNote").textContent = $("weapon").value==="laser" ?
        "Lasers benefit from rushing into close range." : "Torpedoes benefit from keeping distance.";
}
for (const id of slots) $(id).onchange = schematic;
$("designer").onclick = () => {
    for (const id of slots) $(id).value = game.design[id];
    schematic();
    $("blueprint").showModal();
};
$("refit").onclick = () => command("design",{target:Object.fromEntries(slots.map(id=>[id,$(id).value]))});
$("mission").onchange = $("cargo").onchange = update;
$("stop").onclick = () => command("stop",{source});
const tasks = {survey:"Deploy scout beacon", settle:"Found colony", send:"Dispatch fleet",
               haul:"Send freighter", route:"Supply every 12s"};

function expeditionPanel(a,b,p,live) {
    const own = p.owner===game.seat;
    const valid = a.owner===game.seat;
    $("historyBattle").disabled = !game.battles.length;
    $("historyBattle").textContent = "Battle reports · "+game.battles.length;
    $("transfer").disabled = !valid;
    $("transfer").textContent = transferring ? "Click a friendly world · Cancel" : "Choose friendly destination";
    const lobby = game.phase==="lobby";
    for (const id of ["designer","profile","orders","signals"]) $(id).hidden = false;
    for (const id of [...axes,"trait","adopt"]) $(id).disabled = !lobby;
    $("refit").disabled = !lobby && !live;
    $("colony").hidden = !own;
    $("forge").hidden = $("rally").hidden = !own;
    $("intel").textContent = p.unknown ? "Send a scout to reveal nearby worlds." : "";
    if (!own) {
        $("owner").textContent = p.unknown ? "Uncharted" : p.owner<0 ? "Uninhabited" :
            game.houses[p.owner]+(p.capital ? " · Capital" : "");
        $("stats").textContent = p.unknown || p.owner<0 ? "" :
            Math.floor(p.ships)+" ships · "+p.defense+" SDI · "+Math.floor(p.population)+"M";
    }
    const friendly = b?.owner===game.seat;
    $("transfer").hidden = !game.worlds.some(w=>w.owner===game.seat && w.id!==source);
    const choices = !b || b.unknown ? ["survey"] : friendly ? ["haul","route","send"] :
        b.owner===-1 ? ["settle","survey"] : ["send","survey"];
    const menu = $("mission");
    const signature = [source,target,...choices].join();
    if (menu.dataset.signature!==signature) {
        menu.dataset.signature = signature;
        menu.replaceChildren(...choices.map(k=>new Option(tasks[k],k)));
    }
    const task = menu.value, military = task==="send";
    $("share").parentElement.hidden = !military;
    $("cargo").hidden = !["haul","route"].includes(task);
    $("stop").hidden = !a.route;
    $("stop").disabled = !live;
    if (a.route) $("stop").textContent = "Stop "+a.route[1]+" → "+world(a.route[0]).name;
    $("reports").replaceChildren(...game.reports.map(([t,text])=>{
        const entry = document.createElement("p");
        entry.textContent = stamp(t)+" · "+text;
        return entry;
    }));
    const ready = valid && b && b!==a;
    menu.disabled = !ready;
    $("send").disabled = !live || !ready;
    $("manifest").textContent = "";
    if (!ready) {
        $("send").textContent = "Select destination";
        return;
    }
    const ly = Math.hypot(a.x-b.x,a.y-b.y);
    const cruiser = military && game.design.hull==="cruiser";
    const speed = a.speed*(task==="survey" ? 1.5 : cruiser ? .8 : 1);
    const eta = Math.ceil(ly/speed/game.pace);
    const requested = military ? Math.max(0,Math.min(Math.floor(a.ships)-1,Math.floor(a.ships*Number($("share").value)/100))) : 1;
    const capacity = Math.max(0,(Math.floor(a.fuel)-Math.ceil(ly/10))*100);
    const ships = military ? Math.min(requested,capacity) : 1;
    const fuel = Math.ceil(ly/10)+Math.ceil(Math.max(1,ships)/100);
    const extras = task==="settle" ? " · 5M + 4 Fe + 4 Ge" : cruiser ? " · "+Math.ceil(ships/5)+" Fe" : "";
    $("manifest").textContent = ships+(ships===1?" hull · ":" hulls · ")+fuel+"/"+Math.floor(a.fuel)+" fuel"+extras+(ships<requested?" · fuel limit":"");
    $("send").textContent = (task==="route" ? "Set route" : "Launch")+" · "+stamp(eta);
    const needs = task==="settle" ? [4,0,4] : cruiser ? [Math.ceil(ships/5),0,0] :
        task==="haul" ? ["ironium","boranium","germanium"].map(k=>k===$("cargo").value?10:0) : [];
    const shortage = materials.filter((_,i)=>a.minerals[i]<needs[i]);
    if (shortage.length || ((task==="settle" || (task==="haul" && $("cargo").value==="people")) && a.population<6)) {
        $("send").disabled = true;
        $("send").textContent = shortage.length ? "Need "+shortage.join(", ") : "Need 6M population";
    }
    if (task!=="route" && (ships<1 || a.ships<ships+1 || a.fuel<fuel)) {
        $("send").disabled = true;
        $("send").textContent = a.fuel<fuel ? "Refueling" : "Need spare hull";
    }
}

$("transfer").onclick = () => {
    transferring = !transferring;
    update();
};
$("dismiss").onclick = () => $("combat").close();
$("historyBattle").onclick = () => {
    const entries = $("battles");
    entries.replaceChildren();
    for (const battle of game.battles) {
        const box = document.createElement("article");
        const heading = document.createElement("h3");
        heading.textContent = stamp(battle.time)+" · "+world(battle.site).name;
        box.append(heading);
        for (const [seat,design] of [[battle.attacker,battle.attack],[battle.defender,battle.guard]]) {
            const fleet = document.createElement("p");
            fleet.style.color = palette[seat];
            fleet.textContent = game.houses[seat]+" · "+slots.map(k=>design[k]).join(" / ");
            box.append(fleet);
        }
        line(box, "Attack / Guard",battle.initial.join(" / "),"white");
        line(box, "Intercepted by SDI",battle.intercepted,"#ffbf78");
        battle.rounds.forEach((pair,i)=>line(box,
            i===battle.rounds.length-1 ? "After close combat" : "Volley "+(i+1),pair.join(" / "),"white"));
        entries.append(box);
    }
    $("combat").showModal();
};
