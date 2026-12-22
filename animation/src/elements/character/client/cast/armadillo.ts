/**
 * Armadillo of modelling clay: a real volume (a distance field walked by a fragment shader), finger marks that change on
 * every pose, twelve poses a second. It rolls into a ball when it gets worried.
 *
 * Grey skin, a round graphite shell on the back, small round ears and a thin snout, on purpose: the first drawing
 * (`character.client` v1, orange, with a shell cap and tall ears) looked like Fuleco, the mascot of the 2014 World Cup,
 * and the user had it replaced. Keep away from those three.
 */
import { blinks, clamp, lerp } from './canvas.ts';
import { look } from './look.ts';

const VS = 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';
const FS = `precision highp float;
uniform vec2 uR;uniform float uBola,uEx,uPi,uSem,uEsq;
uniform float uAb,uG;uniform vec3 uC,uH,uHr,uMd,uMe,uPd,uPe;uniform float uTilt;
mat2 R(float a){float c=cos(a),s=sin(a);return mat2(c,-s,s,c);}
float h1(vec3 p){return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453);}
float no(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h1(i),h1(i+vec3(1,0,0)),f.x),mix(h1(i+vec3(0,1,0)),h1(i+vec3(1,1,0)),f.x),f.y),mix(mix(h1(i+vec3(0,0,1)),h1(i+vec3(1,0,1)),f.x),mix(h1(i+vec3(0,1,1)),h1(i+vec3(1,1,1)),f.x),f.y),f.z);}
float el(vec3 p,vec3 r){float k=length(p/r);return k*(k-1.)/max(length(p/(r*r)),1e-4);}
float cx(vec3 p,vec3 b,float r){vec3 q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r;}
float cap(vec3 p,vec3 a,vec3 b,float r1,float r2){vec3 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/max(dot(ba,ba),1e-4),0.,1.);return length(pa-ba*h)-mix(r1,r2,h);}
float sm(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
vec2 U(vec2 a,vec2 b){return a.x<b.x?a:b;}
vec2 S(vec2 a,vec2 b,float k){return vec2(sm(a.x,b.x,k),a.x<b.x?a.y:b.y);}
vec3 HL(vec3 p){vec3 q=p-uH;q.xy=R(-uHr.z)*q.xy;q.xz=R(-uHr.x)*q.xz;q.yz=R(uHr.y)*q.yz;return q/ (1.-uBola*.55);}
vec3 BL(vec3 p){vec3 q=p-uC;q.xy=R(-uTilt)*q.xy;q.xz=R(-.72)*q.xz;return q;}
// Mouth: distance in xy of the face, negative inside.
float boca(vec2 q){q-=vec2(0.,-.235);
 if(uEx<.5){float y=.022*sin(q.x*26.);return max(abs(q.y-y+q.x*.12)-.017,abs(q.x)-.16);}
 if(uEx<1.5){float ry=.03+.10*uAb;q.y+=ry-.03;return (length(q/vec2(.135,ry))-1.)*ry;}
 if(uEx<2.5)return max(abs(q.y-2.2*q.x*q.x+.01)-.016,abs(q.x)-.13);
 float a=length(q-vec2(0.,.06))-.2;return max(a,q.y-.03);}
vec2 mapa(vec3 p){
 vec2 r=vec2(1e5,0.);
 float env=length((p-vec3(-.9,1.8,0.))/vec3(1.,1.35,1.))-1.75;
 if(env>.35)return U(r,vec2(env,2.));
 float vb=1.-uBola;
 vec3 q=BL(p);vec3 rb=mix(vec3(.55,.76,.50)*vec3(1./sqrt(uEsq),uEsq,1./sqrt(uEsq)),vec3(.72),uBola);
 float co=el(q-vec3(0.,0.,.06*vb),rb);
 // Shell with bands.
 float casc=el(q+vec3(0.,-.12*vb,.22*vb),rb*mix(vec3(1.52,1.34,1.6),vec3(1.1),uBola));
 float fa=q.y*9.+q.z*2.2*vb;casc-=.045*sqrt(abs(sin(fa)));
 float corte=dot(q,normalize(vec3(0.,.12,1.)))-mix(-.30,1.5,uBola);
 casc=max(casc,corte-.02);casc=max(casc,-(co-.0)+.0-.2);
 vec2 t=vec2(co,2.);t=S(t,vec2(casc,1.),.05);
 // Belt.
 float ci=length(vec2(length(q.xz/vec2(rb.x,rb.z))-1.,(q.y+.30)*2.2)*.42)-.085;if(uBola<.3)t=U(t,vec2(max(ci,-q.y-.42),3.));
 if(uBola<.3)t=U(t,vec2(cx(q-vec3(.02,-.29,.60),vec3(.09,.075,.05),.03),5.));
 // Tail.
 vec3 k=q;t=S(t,vec2(cap(k,vec3(0.,-.45,-.45),mix(vec3(-.35,-.72,-1.),vec3(-.1,-.2,-.5),uBola),.2,.06),1.),.12);
 // Legs.
 vec3 hp=uC+vec3(0.,-.5*vb,0.);
 for(int i=0;i<2;i++){vec3 f=i==0?uPd:uPe;f=mix(f,uC,uBola*.8);vec3 a=hp+vec3(i==0?.24:-.24,0.,.05);
  float l=cap(p,a,f+vec3(0.,.16,0.),.2,.17);l=sm(l,el(p-f-vec3(.05,.1,.09),vec3(.19,.115,.25)),.1);t=S(t,vec2(l,2.),.08);
  for(int j=0;j<3;j++)t=U(t,vec2(el(p-f-vec3(.05+float(j-1)*.11,.055,.32),vec3(.048,.045,.07)),5.));}
 // Head. The snout is longer than the ball is wide: it shortens on the way in.
 vec3 h=HL(p);float ce=el(h,vec3(.47,.41,.43));ce=sm(ce,el(h-vec3(0.,-.2,.2),vec3(.33,.21,.31)),.12);
 ce=sm(ce,cap(h,vec3(0.,.0,.3),vec3(0.,-.10,1.12-.4*uBola),.20,.075),.12);
 float bo=boca(h.xy);if(h.z>.2)ce+=.05*smoothstep(.02,-.02,bo);
 float cp=max(el(h-vec3(0.,.03,-.05),vec3(.30,.30,.30)),-(dot(h,normalize(vec3(0.,.75,-.62)))-.13));cp-=.014*abs(sin(h.x*13.))*abs(sin(h.z*13.));
 vec2 c=S(vec2(ce,2.),vec2(cp,1.),.04);
 for(int i=0;i<2;i++){float s=i==0?1.:-1.;vec3 e=h-vec3(s*.44,.24,-.12);e.xy=R(s*.9)*e.xy;float o=el(e-vec3(0.,.1,0.),vec3(.13,.16,.07));o=max(o,-el(e-vec3(0.,.1,.08),vec3(.08,.10,.05)));c=S(c,vec2(o,1.),.06);
  vec3 y=h-vec3(s*.2,.115,.345);c=U(c,vec2(length(y)-(uEx>.5&&uEx<1.5?.13:.125),4.));
  vec3 w=h-vec3(s*.21,uEx>.5&&uEx<1.5?.30:(uEx<.5&&s>0.?.31:.265),.40);float an=uEx<.5?-.12:uEx<1.5?-.15*s:uEx<2.5?-.05*s:-.2*s;w.xy=R(an)*w.xy;c=U(c,vec2(cap(w,vec3(-.09,0.,-.0),vec3(.09,0.,-.0),.032,.032),6.));}
 c=U(c,vec2(el(h-vec3(0.,-.09,1.19-.4*uBola),vec3(.08,.065,.06)),6.));
 c.x*=(1.-uBola*.55);
 t=S(t,c,.03);
 // Arms.
 for(int i=0;i<2;i++){vec3 m=i==0?uMd:uMe;m=mix(m,uC,uBola*.85);vec3 a=uC+vec3(i==0?.42:-.42,.36*vb,.16);a.xy=uC.xy+R(uTilt)*(a.xy-uC.xy);
  vec3 cot=(a+m)*.5+vec3(i==0?.05:-.12,-.17,.08)*clamp(1.4-length(a-m),0.,1.);
  float b=cap(p,a,cot,.125,.11);b=sm(b,cap(p,cot,m,.11,.1),.05);b=sm(b,length(p-m)-.145,.06);t=S(t,vec2(b,2.),.05);
  {for(int j=0;j<3;j++){vec3 dr=normalize(m-cot);vec3 pe=normalize(cross(dr,vec3(0.,0.,1.)));t=S(t,vec2(cap(p,m,m+dr*.2+pe*float(j-1)*.12,.06,.045),2.),.03);}}
 }
 // Keys on the belt.
 if(uBola<.3){vec3 k=q-vec3(.34,-.40,.52);t=U(t,vec2(length(vec2(length(k.xy)-.085,k.z))-.016,11.));
  t=U(t,vec2(cap(k,vec3(.0,-.09,.02),vec3(-.05,-.27,.03),.026,.026),11.));t=U(t,vec2(cap(k,vec3(.02,-.09,.0),vec3(.08,-.25,.02),.026,.026),11.));}
 return U(r,t);
}
vec3 N(vec3 p){vec2 e=vec2(.002,-.002);return normalize(e.xyy*mapa(p+e.xyy).x+e.yyx*mapa(p+e.yyx).x+e.yxy*mapa(p+e.yxy).x+e.xxx*mapa(p+e.xxx).x);}
float som(vec3 o,vec3 d){float r=1.,t=.03+.05*h1(vec3(gl_FragCoord.xy,1.));for(int i=0;i<30;i++){float h=mapa(o+d*t).x;r=min(r,9.*h/t);t+=clamp(h*.8,.02,.18);if(r<.02||t>3.5)break;}return smoothstep(0.,1.,clamp(r,0.,1.));}
vec3 lin(vec3 c){return pow(c,vec3(2.2));}
void main(){
 vec2 uv=gl_FragCoord.xy/uR;vec2 P=vec2(uv.x*4.-2.,uv.y*4.8-.4);
 float pi=.17,cp=cos(pi),sp=sin(pi);vec3 f=vec3(0.,-sp,-cp),u=vec3(0.,cp,-sp);
 vec3 ro=vec3(P.x,1.25,0.)+u*((P.y-1.25))-f*5.;
 float t=2.;vec2 h;bool ac=false;
 for(int i=0;i<96;i++){h=mapa(ro+f*t);if(h.x<.0016){ac=true;break;}t+=h.x*.85;if(t>8.5)break;}
 vec3 L=normalize(vec3(.50,.85,.66));
 if(!ac){gl_FragColor=vec4(0.);return;}
 vec3 col,p=ro+f*t;
  vec3 n=N(p);float m=h.y;
  // Finger marks: other ones on every pose.
  vec3 g=vec3(no(p*9.+uSem*3.1),no(p*9.+40.+uSem*3.1),no(p*9.+80.+uSem*3.1))-.5;vec3 g2=vec3(no(p*34.+uSem),no(p*34.+9.),no(p*34.+21.))-.5;
  float am=m==4.?.0:1.;n=normalize(n+(g*.34+g2*.13)*am);
  vec3 a=lin(vec3(.86,.74,.72));
  if(m<1.5){vec3 q=BL(p);a=lin(vec3(.33,.31,.34));a=mix(a,a*2.6,smoothstep(.35,.0,abs(sin(q.y*9.+q.z*2.2*(1.-uBola))))*step(p.y,uH.y-.38+uBola*3.));}
  else if(m<2.5){vec3 hh=HL(p);if(hh.z>.2&&length(hh)<.95){float b=boca(hh.xy);if(b<0.&&hh.z<.62&&hh.z>.28){a=(uEx>.5&&uEx<1.5)||uEx>2.5?mix(lin(vec3(.18,.03,.05)),lin(vec3(.82,.25,.30)),smoothstep(-.235-.13*uAb,-.27-.16*uAb,hh.y)):lin(vec3(.25,.10,.08));if(uEx>2.5&&hh.y>-.265)a=vec3(.9);}
    a=mix(a,lin(vec3(.93,.58,.5)),.5*smoothstep(.13,.04,length((hh-vec3(.33,-.08,.3))*vec3(1.,1.3,1.))));}}
  else if(m<3.5)a=uG>.5?vec3(.05):lin(vec3(.745,.086,.133));
  else if(m<4.5){vec3 hh=HL(p);float s=sign(hh.x);vec3 y=normalize(hh-vec3(s*.2,.115,.345));bool fe=uEx>2.5||uPi>.5;
    if(fe){a=lin(vec3(.86,.74,.72));float ar=abs(length(y.xy-vec2(.08,-.62))-.86);if(uEx<2.5)ar=abs(length(y.xy-vec2(.08,.7))-.8);if(ar<.17&&y.z>.0&&abs(y.x-.08)<.72)a=vec3(.01);}
    else{a=vec3(.93);vec3 ol=normalize(uEx<.5?vec3(.22,-.05,1.):uEx<1.5?vec3(.05,.02,1.):uEx<2.5?vec3(.26,.04,1.):vec3(0.,0.,1.));float c=dot(y,ol);float li=uEx>.5&&uEx<1.5?.83:.80;if(c>li)a=vec3(.008);if(dot(y,normalize(ol+vec3(-.28,.34,0.)))>.978)a=vec3(1.);}}
  else if(m<5.5)a=lin(vec3(.95,.92,.86));
  else if(m<6.5)a=lin(vec3(.10,.08,.08));
  else a=lin(vec3(.66,.66,.68));
  float d=max(dot(n,L),0.)*som(p+n*.02,L);float ao=1.;for(int i=1;i<5;i++){float e=float(i)*.055;ao-=(e-mapa(p+n*e).x)*(1.7/float(i));}ao=clamp(ao,.15,1.);
  float ri=pow(1.-max(dot(n,-f),0.),3.);
  col=a*(d*vec3(1.10,1.02,.92)*1.12+(.36+.20*n.y)*vec3(.92,.96,1.05)*ao+.10*max(dot(n,normalize(vec3(.8,.1,.3))),0.));
  col+=pow(max(dot(reflect(f,n),L),0.),22.)*(m==4.?.6:.07)*d+ri*.05*ao;
 gl_FragColor=vec4(pow(clamp(col,0.,1.),vec3(1./2.2)),1.);
}`;

interface Engine {
  canvas: HTMLCanvasElement;
  gl: WebGLRenderingContext;
  set: (name: string, ...values: number[]) => void;
  /** What is painted now: the clay changes twelve times a second, the frame thirty. */
  painted: string;
}
let engine: Engine | undefined;

function start(): Engine {
  const canvas = document.createElement('canvas');
  const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true, antialias: false });
  if (!gl) throw new Error('runtime.render_failed: o tatu de massinha precisa de WebGL');
  const program = gl.createProgram()!;
  for (const [type, source] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]] as const) {
    const shader = gl.createShader(type)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(`runtime.render_failed: shader do tatu de massinha: ${gl.getProgramInfoLog(program)}`);
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const corner = gl.getAttribLocation(program, 'a');
  gl.enableVertexAttribArray(corner);
  gl.vertexAttribPointer(corner, 2, gl.FLOAT, false, 0, 0);
  const places = new Map<string, WebGLUniformLocation | null>();
  const set = (name: string, ...values: number[]) => {
    if (!places.has(name)) places.set(name, gl.getUniformLocation(program, name));
    const place = places.get(name)!;
    if (values.length === 1) gl.uniform1f(place, values[0]);
    else if (values.length === 2) gl.uniform2f(place, values[0], values[1]);
    else gl.uniform3f(place, values[0], values[1], values[2]);
  };
  return { canvas, gl, set, painted: '' };
}

const FACES = { worried: 0, talking: 1, listening: 2, relieved: 3 } as const;
/** Seconds rolled into a ball. */
const ROLL = 0.42;
/** From units of the stage to the space of the clay; z in hundredths, to the viewer. */
const at = (x: number, y: number, z = 0): [number, number, number] => [(x - 200) / 100, (440 - y) / 100, z / 100];

// x, y in units of the stage; z in hundredths to the viewer.
const poses = {
  worried: { x: 118, y: 310, tilt: -0.02, esq: 1, hx: 124, hy: 194, hw: 0.55, hp: 0.08, hrr: 0.1, mx: 150, my: 258, mz: 76, ex: 104, ey: 262, ez: 80 },
  talking:       { x: 118, y: 306, tilt: 0.02, esq: 1.02, hx: 120, hy: 186, hw: 0.5, hp: -0.04, hrr: -0.05, mx: 202, my: 224, mz: 46, ex: 54, ey: 300, ez: 44 },
  listening:     { x: 116, y: 310, tilt: -0.05, esq: 1, hx: 126, hy: 194, hw: 0.62, hp: 0.04, hrr: 0.22, mx: 152, my: 296, mz: 68, ex: 98, ey: 296, ez: 72 },
  relieved:   { x: 118, y: 308, tilt: 0.03, esq: 1.02, hx: 120, hy: 190, hw: 0.40, hp: -0.04, hrr: -0.08, mx: 138, my: 266, mz: 80, ex: 54, ey: 302, ez: 44 },
};

export const armadillo = look({
  poses,
  seconds: 0.45,
  arm: { x: 158, y: 268, length: 105 },
  ease: (k) => k * k * (3 - 2 * k),
  fps: 12,
  draw(c, p, { scale }) {
    engine ??= start();
    const { canvas, gl, set } = engine;
    // Twice the size, because the shader has no smooth edges of its own.
    const width = Math.round(Math.min(800 * scale, 1320));
    const height = Math.round(width * 1.2);
    const ball = p.state === 'worried' && p.local < ROLL ? Math.sin(clamp(p.local / ROLL) * Math.PI) : 0;
    const tick = Math.floor(p.t * 12 + 1e-6);
    const wanted = JSON.stringify([width, { ...p, t: tick }]);
    if (engine.painted !== wanted) {
      engine.painted = wanted;
      [canvas.width, canvas.height] = [width, height];
      gl.viewport(0, 0, width, height);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      const breath = Math.sin(p.t * 4) * 0.8;
      const up = -30 * ball;
      set('uR', width, height);
      set('uBola', ball);
      set('uEx', FACES[p.face]);
      set('uPi', blinks(p.t) ? 1 : 0);
      set('uSem', tick % 5);
      set('uEsq', p.esq * (1 + breath * 0.008));
      set('uTilt', p.tilt);
      set('uAb', p.mouth);
      set('uG', p.graphite ? 1 : 0);
      set('uC', ...at(p.x, p.y + up));
      set('uH', ...at(lerp(p.hx, p.x, ball), lerp(p.hy, p.y, ball) + up + breath * (1 - ball), 12));
      set('uHr', p.hw, p.hp, p.hrr);
      set('uMd', ...at(p.mx, p.my + up + breath, p.mz));
      set('uMe', ...at(p.ex, p.ey + up + breath, p.ez));
      set('uPd', ...at(148, 440 + up * 0.92, 12));
      set('uPe', ...at(90, 440 + up * 0.92, 12));
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    c.imageSmoothingEnabled = true;
    c.imageSmoothingQuality = 'high';
    c.drawImage(canvas, 0, 0, 400, 480);
  },
});
