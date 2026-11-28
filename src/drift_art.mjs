// Hand-drawn silhouettes in local coordinates, painted once into each flight texture.
function metal(ctx, x0, y0, x1, y1, stops) {
  const fill = ctx.createLinearGradient(x0, y0, x1, y1);
  for (const [at, color] of stops) fill.addColorStop(at, color);
  return fill;
}

function shape(ctx, d, fill, outline, width = 1.4) {
  const p = new Path2D(d);
  if (fill) { ctx.fillStyle = fill; ctx.fill(p); }
  if (outline) { ctx.strokeStyle = outline; ctx.lineWidth = width; ctx.stroke(p); }
}

function oval(ctx, x, y, rx, ry, angle, fill) {
  ctx.beginPath();
  ctx.ellipse(x, y, rx, ry, angle, 0, 2 * Math.PI);
  ctx.fillStyle = fill;
  ctx.fill();
}

function astronaut(ctx) {
  const edge = '#282e37', joint = '#48505a';
  const suit = (x, y, w, h) => metal(ctx, x, y, x + w, y + h, [
    [0, '#fff5d9'], [0.28, '#e5deca'], [0.56, '#bcb9ac'], [0.79, '#82878a'], [1, '#505767']
  ]);
  // Backpack, rail, reserve gas cylinder.
  shape(ctx, 'M-38-35 Q-47-35-49-28 L-53 10 Q-53 18-47 19 L-27 23 L-19-29Z',
    suit(-48, -24, 27, 25), edge, 2.2);
  shape(ctx, 'M-48-23 L-40-25 L-43 15 L-51 12Z', '#737777');
  shape(ctx, 'M-47-17 L-42-18 M-48-11 L-43-12 M-49-5 L-44-6', null, '#afb4a9', 1.8);
  shape(ctx, 'M-37-31 Q-36-36-31-35 L-27-33 L-30 18 L-38 16Z', '#b9996b', edge);
  // Far leg tucked aft. The boot and knee are visibly separated from the near leg.
  shape(ctx, 'M-22 11 Q-36 17-40 37 Q-42 44-35 49 Q-31 53-23 44 L-10 24Z',
    suit(-38, 21, 23, 24), edge, 2.2);
  shape(ctx, 'M-44 34 Q-48 31-53 37 L-66 50 L-56 59 L-31 45 L-36 38Z',
    suit(-59, 35, 24, 24), edge, 2.1);
  shape(ctx, 'M-64 47 Q-69 46-71 51 L-82 59 Q-85 65-81 69 L-72 71 L-53 57Z',
    '#666b6c', edge, 2.2);
  shape(ctx, 'M-82 65 L-73 67 L-56 54 L-53 58 L-72 73 Q-84 73-82 65Z', '#333b44');
  shape(ctx, 'M-43 39 Q-39 42-36 47 M-47 42 Q-44 46-41 48', null, joint, 2.1);
  // Far sleeve drifts outward behind the pack.
  shape(ctx, 'M-29-25 Q-42-30-47-19 L-55-5 L-70-12 L-74-4 L-58 8 Q-51 12-45 5 L-30-9Z',
    suit(-61, -22, 30, 30), edge, 2.2);
  shape(ctx, 'M-69-14 L-72-1 L-78-3 L-79-8 L-85-13 Q-87-18-82-18 L-76-15 L-78-21 Q-75-24-71-19Z',
    '#c7c4b5', edge, 1.8);
  shape(ctx, 'M-70-13 L-73-3 M-51-5 L-46-1', null, joint, 3);
  // Near leg bends forward at the hip before falling away at the knee.
  shape(ctx, 'M-18 13 Q-3 11 5 20 L23 36 Q29 43 21 51 Q12 57 3 50 L-20 35 Q-28 27-18 13Z',
    suit(-10, 20, 30, 30), edge, 2.2);
  shape(ctx, 'M11 45 Q15 39 22 41 Q31 43 28 51 L17 75 L1 68Z',
    suit(8, 49, 19, 25), edge, 2.2);
  shape(ctx, 'M3 63 L20 70 L17 77 L0 71Z', '#9c6851');
  shape(ctx, 'M1 68 Q8 72 16 73 L15 81 Q14 85 5 85 L-15 83 Q-21 79-17 74 L-3 74Z',
    suit(-10, 71, 21, 15), edge, 2.3);
  shape(ctx, 'M-18 79 Q-4 81 14 80 L14 85 Q0 88-16 84Z', '#39424c');
  shape(ctx, 'M11 41 Q16 46 23 46 M8 47 Q13 51 19 51 M6 53 L16 57', null, joint, 1.7);
  // Chest harness, hose and the warm seam stripes on the outer fabric.
  shape(ctx, 'M-30-28 Q-21-34-5-30 L10-20 Q15-13 10 1 L1 21 Q-6 29-24 23 L-35 16 Q-38 3-37-9Z',
    suit(-31, -22, 42, 47), edge, 2.5);
  shape(ctx, 'M-28-26 Q-33-7-29 16 L-24 22 M4-23 Q9-14 4-8', null, '#77766b', 3.3);
  shape(ctx, 'M-18-20 L-1-18 L0-4 L-19-5Z', '#626b68', edge);
  shape(ctx, 'M-16-18 L-3-17 L-3-12 L-17-13Z', '#9fbfc0');
  oval(ctx, -14, -8.5, 1.3, 1.3, 0, '#f5a357');
  shape(ctx, 'M-32 5 Q-31 16-22 15 Q-15 15-15 2', null, edge, 4);
  shape(ctx, 'M-32 5 Q-31 16-22 15 Q-15 15-15 2', null, '#cfaf77', 1.7);
  shape(ctx, 'M-30 15 Q-15 21 1 17 L0 22 Q-11 26-26 21Z', '#68695f');
  // Near arm and articulated glove, raised gently toward the visor.
  shape(ctx, 'M7-24 Q18-26 23-18 L31-4 L43-12 L49-3 L32 11 Q26 15 20 9 L8-4 Q2-11 7-24Z',
    suit(14, -20, 28, 30), edge, 2.2);
  shape(ctx, 'M15-21 Q21-17 24-10 L19-7 L11-17Z', '#bf7154');
  shape(ctx, 'M21 2 L28-1 M25 6 L30 3 M38-8 L44 0', null, joint, 2.2);
  shape(ctx, 'M42-14 L47-18 L49-25 Q51-28 54-25 L53-20 L59-24 Q62-24 62-20 L54-10 Q55-6 48-2Z',
    suit(46, -22, 11, 17), edge, 1.8);
  shape(ctx, 'M44-13 L50-6', null, '#8c624b', 3);
  // Thick pressure ring, asymmetric canopy with a lit brow and reflected horizon.
  shape(ctx, 'M-20-32 Q-9-40 12-33 L13-25 Q-2-18-19-25Z', '#676a64', edge, 2.4);
  const shell = ctx.createRadialGradient(-12, -66, 2, 0, -48, 33);
  for (const [at, c] of [[0,'#fffbe8'],[.45,'#e3dfcd'],[.78,'#aaa99d'],[1,'#67717c']]) shell.addColorStop(at,c);
  shape(ctx, 'M-23-44 Q-30-57-18-71 Q-8-83 8-78 Q26-75 28-56 Q30-40 15-32 Q-6-23-20-35Z',
    shell, edge, 2.5);
  const lens = metal(ctx, -1, -70, 12, -34, [[0,'#181c2c'],[.34,'#293d50'],[.55,'#46575d'],[.63,'#c08c51'],[.7,'#584633'],[1,'#121d29']]);
  shape(ctx, 'M-10-65 Q2-75 16-67 Q27-61 24-49 Q22-38 6-36 Q-9-34-15-46 Q-19-56-10-65Z',
    lens, '#62584c', 3.6);
  shape(ctx, 'M-13-60 Q-3-73 12-69 M-15-58 L-15-53', null, '#fff3c7', 2.2);
  shape(ctx, 'M-7-63 Q-3-66 2-66', null, '#d6e5e1', 1.5);
  oval(ctx,-22,-47,4,5,-.2,'#666c69');
  oval(ctx,-22.8,-47.8,1.7,2.5,-.2,'#c6c0ad');
}

function burger(ctx) {
  ctx.rotate(-0.13);
  const edge = '#462c22';
  const bread = (top, bottom) => metal(ctx,-22,top,4,bottom,[
    [0,'#ffdd93'],[.27,'#eeb368'],[.55,'#cd813e'],[.82,'#995423'],[1,'#704125']
  ]);
  // Heel, patty, cheese and tomato follow a shared curved silhouette.
  shape(ctx,'M-81 19 C-65 8 64 7 82 18 C86 27 77 40 58 46 C25 58-33 56-62 44 Q-81 39-81 19Z',
    bread(12,52),edge,2.3);
  shape(ctx,'M-77 22 C-51 37 43 43 78 22 Q70 32 54 36 C18 46-47 42-72 31Z','#eca95b');
  shape(ctx,'M-76 10 Q-82 7-85 13 L-81 22 Q-72 27-66 24 Q-57 31-47 28 Q-37 35-20 30 Q-6 36 7 31 Q25 35 38 28 Q55 31 63 24 Q80 26 83 18 Q88 14 79 8 C50-8-46-7-76 10Z',
    metal(ctx,-35,5,-15,32,[[0,'#986447'],[.4,'#74452c'],[.75,'#573321'],[1,'#392925']]),edge,2);
  shape(ctx,'M-72 13 Q-26-2 34 3 L77 11 L58 14 L45 25 L24 15 L2 17 L-21 28 L-30 17 Q-52 21-72 13Z',
    metal(ctx,-30,2,2,28,[[0,'#ffdc68'],[.56,'#ffb732'],[1,'#c27423']]),'#a86422',1.1);
  shape(ctx,'M-76 1 Q-65-8-40-3 Q-13-9 14-4 Q41-8 59-2 Q77-2 80 4 L75 12 C40 22-33 19-74 11Z',
    metal(ctx,-25,-3,-19,18,[[0,'#ff8155'],[.5,'#d44829'],[1,'#96331e']]),'#93402c',1.4);
  shape(ctx,'M-84-5 Q-79-12-67-8 Q-58-14-48-8 Q-36-12-23-7 Q-9-15 3-8 Q16-12 28-5 Q46-11 54-4 Q65-11 75-7 L85-3 L80 4 L69 3 L61 9 L51 6 L39 11 L30 7 L18 12 L7 7 L-5 11 L-19 5 L-29 10 L-43 5 L-58 7 L-68 1 L-77 4Z',
    metal(ctx,-42,-11,0,13,[[0,'#b6ce74'],[.5,'#86a65c'],[1,'#426448']]),'#52673a',1.6);
  // Dome light models a rounded toasted top with a darker edge and rough crumb.
  const crown = ctx.createRadialGradient(-28,-46,3,0,-18,79);
  for (const [at,c] of [[0,'#ffe0a0'],[.31,'#f0bb73'],[.67,'#d88f49'],[.9,'#aa6535'],[1,'#845031']]) crown.addColorStop(at,c);
  shape(ctx,'M-83-9 C-84-27-67-48-45-55 C-24-63 0-63 21-59 C51-56 73-40 81-20 Q86-10 80-5 C57 10-48 13-78 0 Q-84-2-83-9Z',
    crown,edge,2.1);
  shape(ctx,'M-79-5 C-47 7 50 8 80-8 M-65-37 Q-56-46-46-48',null,'#efbd7a',1.6);
  const seeds=[[-62,-23,-.85],[-51,-36,-.56],[-33,-47,-.47],[-21,-32,.1],[-48,-17,.38],[-36,-24,-.9],[-12,-49,-.1],[4,-40,.6],[16,-52,.52],[26,-30,-.52],[41,-40,.8],[56,-28,.72],[63,-15,.23],[37,-14,-.17],[9,-17,.9],[-9,-12,.13],[-21,-22,-.6]];
  for(const [x,y,a] of seeds) {
    oval(ctx,x+.45,y+1.3,3.2,1.45,a,'#b17d48');
    oval(ctx,x,y,3.1,1.35,a,'#ffe5a8');
  }
}

export function paintTraveler(ctx, kind) {
  ctx.save();
  ctx.scale(.01,.01);
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  if (kind === 'astronaut') astronaut(ctx);
  else if (kind === 'burger') burger(ctx);
  ctx.restore();
}
