// Runs FighterHit.cs of lesson 10-07 together with FighterMove.cs of 8-04, without Unity: small stand-ins for Unity's
// classes, an Animator with the arrows of both lessons, and the way of Hit Point as it stands in the exported file.
// It proves the logic of the scripts, not that Unity takes them. With Mono installed:
//   node scripts/run-blender.mjs solutions/10-07-the-hit.py --path /tmp/path.txt
//   mcs -out:/tmp/hit.exe solutions/unity/FighterHitTest.cs lessons/assets/10-07-the-hit/FighterHit.cs lessons/assets/8-04-fighter-in-unity/FighterMove.cs && mono /tmp/hit.exe /tmp/path.txt
using System; using System.Collections.Generic; using System.Globalization; using System.IO; using System.Linq; using System.Reflection;
namespace UnityEngine {
 public class TooltipAttribute:Attribute{public TooltipAttribute(string s){}}
 public class DefaultExecutionOrder:Attribute{public int order;public DefaultExecutionOrder(int o){order=o;}}
 public class RequireComponent:Attribute{public RequireComponent(Type t){}}
 public struct Vector3{public float x,y,z;public Vector3(float a,float b,float c){x=a;y=b;z=c;}
  public static Vector3 zero=>new Vector3(0,0,0);public static Vector3 forward=>new Vector3(0,0,1);public static Vector3 back=>new Vector3(0,0,-1);public static Vector3 right=>new Vector3(1,0,0);public static Vector3 left=>new Vector3(-1,0,0);
  public static Vector3 operator+(Vector3 a,Vector3 b)=>new Vector3(a.x+b.x,a.y+b.y,a.z+b.z);public static Vector3 operator-(Vector3 a,Vector3 b)=>new Vector3(a.x-b.x,a.y-b.y,a.z-b.z);public static Vector3 operator*(Vector3 a,float f)=>new Vector3(a.x*f,a.y*f,a.z*f);
  public static bool operator==(Vector3 a,Vector3 b)=>a.x==b.x&&a.y==b.y&&a.z==b.z;public static bool operator!=(Vector3 a,Vector3 b)=>!(a==b);public override bool Equals(object o)=>false;public override int GetHashCode()=>0;
  public float magnitude=>(float)Math.Sqrt(x*x+y*y+z*z);public Vector3 normalized{get{var m=magnitude;return m>0?this*(1/m):zero;}}}
 // Unity turns round Z, then X, then Y.
 public struct Quaternion{public double x,y,z,w;public static Quaternion Q(double a,double b,double c,double d)=>new Quaternion{x=a,y=b,z=c,w=d};public static Quaternion identity=>Q(0,0,0,1);
  static Quaternion Axis(double x,double y,double z,double deg){double h=deg*Math.PI/360,s=Math.Sin(h);return Q(x*s,y*s,z*s,Math.Cos(h));}
  public static Quaternion Euler(float a,float b,float c)=>Axis(0,1,0,b)*Axis(1,0,0,a)*Axis(0,0,1,c);
  public static Quaternion operator*(Quaternion a,Quaternion b)=>Q(a.w*b.x+a.x*b.w+a.y*b.z-a.z*b.y,a.w*b.y-a.x*b.z+a.y*b.w+a.z*b.x,a.w*b.z+a.x*b.y-a.y*b.x+a.z*b.w,a.w*b.w-a.x*b.x-a.y*b.y-a.z*b.z);
  public static Vector3 operator*(Quaternion q,Vector3 v){var r=q*Q(v.x,v.y,v.z,0)*Q(-q.x,-q.y,-q.z,q.w);return new Vector3((float)r.x,(float)r.y,(float)r.z);}
  static double Dot(Quaternion a,Quaternion b)=>a.x*b.x+a.y*b.y+a.z*b.z+a.w*b.w;
  public static float Angle(Quaternion a,Quaternion b){double d=Math.Min(1,Math.Abs(Dot(a,b)));return d>0.9999999?0:(float)(2*Math.Acos(d)*180/Math.PI);}
  public static Quaternion LookRotation(Vector3 v)=>Euler(0,(float)(Math.Atan2(v.x,v.z)*180/Math.PI),0);
  public static Quaternion RotateTowards(Quaternion a,Quaternion b,float d){float g=Angle(a,b);if(g<=d)return b;double t=d/g,o=g*Math.PI/360,s=Dot(a,b)<0?-1:1,p=Math.Sin((1-t)*o)/Math.Sin(o),q=s*Math.Sin(t*o)/Math.Sin(o);return Q(a.x*p+b.x*q,a.y*p+b.y*q,a.z*p+b.z*q,a.w*p+b.w*q);}}
 public static class Mathf{public static float Max(float a,float b)=>Math.Max(a,b);public static int Max(int a,int b)=>Math.Max(a,b);public const float Deg2Rad=(float)(Math.PI/180);public static float Sin(float a)=>(float)Math.Sin(a);}
 public static class Time{public static float deltaTime=1/60f;}
 public class Object{public string name;}
 public static class Debug{public static List<string> log=new List<string>();public static void Log(object o,Object c)=>log.Add(""+o);public static void LogWarning(object o,Object c)=>log.Add("warning: "+o);}
 public struct Color{public static Color red;} public static class Gizmos{public static Color color;public static int balls;public static void DrawWireSphere(Vector3 p,float r)=>balls++;}
 public class GameObject:Object{public List<Component> parts=new List<Component>();public GameObject parent;public List<GameObject> children=new List<GameObject>();public Transform transform;public GameObject(string n,GameObject p=null){name=n;parent=p;if(p!=null)p.children.Add(this);transform=Add<Transform>();}
  public T Add<T>() where T:Component,new(){var c=new T{gameObject=this,name=name};parts.Add(c);return c;}
  public IEnumerable<GameObject> All()=>new[]{this}.Concat(children.SelectMany(c=>c.All()));}
 public class Component:Object{public GameObject gameObject;public Transform transform=>gameObject.transform;
  public T GetComponent<T>() where T:class=>gameObject.parts.OfType<T>().FirstOrDefault();public T[] GetComponentsInChildren<T>()=>gameObject.All().SelectMany(g=>g.parts.OfType<T>()).ToArray();
  public T GetComponentInParent<T>() where T:class{for(var g=gameObject;g!=null;g=g.parent){var f=g.parts.OfType<T>().FirstOrDefault();if(f!=null)return f;}return null;}}
 public class Transform:Component{public Vector3 position;public Quaternion rotation=Quaternion.identity;}
 public class Behaviour:Component{public bool enabled=true;} public class MonoBehaviour:Behaviour{}
 public class Collider:Component{public bool enabled=true;}
 public class CharacterController:Collider{public bool SimpleMove(Vector3 v)=>true;}
 // As the lesson sets it: 1.8 m high, round, and upright.
 public class CapsuleCollider:Collider{public float radius=0.3f,height=1.8f;public Vector3 center=new Vector3(0,0.9f,0);}
 public static class Physics{public static List<CapsuleCollider> all=new List<CapsuleCollider>();
  public static Collider[] OverlapSphere(Vector3 p,float r)=>all.Where(c=>{if(!c.enabled)return false;var m=c.transform.position+c.center;float half=c.height/2-c.radius,y=Math.Max(m.y-half,Math.Min(m.y+half,p.y));return (p-new Vector3(m.x,y,m.z)).magnitude<=r+c.radius;}).ToArray();}
 public struct AnimatorStateInfo{public string n;public float normalizedTime,length;public bool IsName(string s)=>n==s;}
 // Any State goes to Attack, Hit and Heavy by a Trigger. Attack, Hit and Heavy go to Idle at the end of the clip. A blend takes 0.1 s, and only another Trigger stops it.
 public class Animator:Behaviour{public bool applyRootMotion=true;public string now="Idle",next;public float t,u,b;public HashSet<string> on=new HashSet<string>();public List<string> played=new List<string>();
  static readonly Dictionary<string,float> Long=new Dictionary<string,float>{{"Idle",2},{"Walk",1},{"Attack",32/24f},{"Heavy",40/24f},{"Hit",15/24f}};
  public void SetTrigger(string s)=>on.Add(s);public void SetBool(string s,bool v){if(v)on.Add(s);else on.Remove(s);}
  AnimatorStateInfo Info(string s,float t)=>s==null?new AnimatorStateInfo():new AnimatorStateInfo{n=s,normalizedTime=t/Long[s],length=Long[s]};
  public AnimatorStateInfo GetCurrentAnimatorStateInfo(int l)=>Info(now,t);public AnimatorStateInfo GetNextAnimatorStateInfo(int l)=>Info(next,u);
  void Go(string s){if(next!=null){now=next;t=u;}next=s;u=b=0;played.Add(s);}
  public void Step(){if(!enabled)return;float d=Time.deltaTime;t+=d;if(next!=null){u+=d;b+=d;}
   foreach(var s in new[]{"Hit","Attack","Heavy"})if(on.Remove(s)){Go(s);return;}
   if(next!=null){if(b>=0.1f){now=next;t=u;next=null;}return;}
   if(now=="Idle"&&on.Contains("Walking"))Go("Walk");else if(now=="Walk"&&!on.Contains("Walking"))Go("Idle");else if(now!="Idle"&&now!="Walk"&&t>=Long[now]-0.1f)Go("Idle");}}
}
namespace UnityEngine.InputSystem{public class Key{public bool isPressed,wasPressedThisFrame;}
 public class Keyboard{public static Keyboard current=new Keyboard();public Key wKey=new Key(),aKey=new Key(),sKey=new Key(),dKey=new Key(),hKey=new Key(),fKey=new Key(),spaceKey=new Key();}}
class Test{
 static void Is(string w,bool ok){Console.WriteLine((ok?"ok   ":"FAIL ")+w);if(!ok)Environment.ExitCode=1;}
 static List<UnityEngine.Vector3> path;static List<UnityEngine.GameObject> all;static float fps=60;
 static void Call(object o,string m)=>o.GetType().GetMethod(m,BindingFlags.NonPublic|BindingFlags.Instance)?.Invoke(o,null);
 static UnityEngine.GameObject Make(string name,float z,bool player,bool point=true){
  var g=new UnityEngine.GameObject(name);g.transform.position=new UnityEngine.Vector3(0,0,z);if(!player)g.transform.rotation=UnityEngine.Quaternion.Euler(0,180,0);
  g.Add<UnityEngine.Animator>();if(player)g.Add<FighterMove>();else UnityEngine.Physics.all.Add(g.Add<UnityEngine.CapsuleCollider>());g.Add<FighterHit>();
  if(point)new UnityEngine.GameObject("Hit Point",new UnityEngine.GameObject("Sword",new UnityEngine.GameObject("Hand.R",g)));all.Add(g);return g;}
 static int Order(object o)=>o.GetType().GetCustomAttribute<UnityEngine.DefaultExecutionOrder>()?.order??0;
 static T Of<T>(UnityEngine.GameObject g) where T:class=>g.transform.GetComponent<T>();
 static void Start(float rate=60){all=new List<UnityEngine.GameObject>();UnityEngine.Physics.all.Clear();UnityEngine.Debug.log.Clear();fps=rate;UnityEngine.Time.deltaTime=1/rate;}
 static void Wake(){foreach(var g in all)foreach(var p in g.parts.OfType<UnityEngine.MonoBehaviour>())Call(p,"Awake");}
 // Hit Point where the exported file has it. Heavy borrows the way of Attack, four frames later.
 static void Pose(UnityEngine.GameObject g){var a=Of<UnityEngine.Animator>(g);var p=g.All().FirstOrDefault(c=>c.name=="Hit Point");if(p==null)return;
  var n=a.GetNextAnimatorStateInfo(0);var i=n.n!=null?n:a.GetCurrentAnimatorStateInfo(0);float f=i.normalizedTime*i.length*24-(i.n=="Heavy"?4:0);if(i.n!="Attack"&&i.n!="Heavy")f=0;
  f=Math.Max(0,Math.Min(path.Count-1.001f,f));int k=(int)f;p.transform.position=g.transform.position+g.transform.rotation*(path[k]*(1-(f-k))+path[k+1]*(f-k));}
 static void Run(float seconds,Action each=null){int n=(int)Math.Round(seconds*fps);for(int i=0;i<n;i++){
  foreach(var p in all.SelectMany(g=>g.parts.OfType<UnityEngine.MonoBehaviour>()).OrderBy(Order).ToList())if(p.enabled)Call(p,"Update");
  var k=UnityEngine.InputSystem.Keyboard.current;k.spaceKey.wasPressedThisFrame=k.fKey.wasPressedThisFrame=k.hKey.wasPressedThisFrame=false;
  foreach(var g in all){Of<UnityEngine.Animator>(g).Step();Pose(g);}each?.Invoke();}}
 static void Press(Func<UnityEngine.InputSystem.Keyboard,UnityEngine.InputSystem.Key> k)=>k(UnityEngine.InputSystem.Keyboard.current).wasPressedThisFrame=true;
 // The heels and the back are 0.313 m behind the middle of the fighter, measured in Blender in the first pose of the Idle.
 const float Back=0.32f;static readonly UnityEngine.Vector3[] Behind={new UnityEngine.Vector3(0,0,-0.313f),new UnityEngine.Vector3(0,1.7f,-0.313f)};
 static float Lowest(UnityEngine.GameObject g)=>Behind.Min(p=>(g.transform.position+g.transform.rotation*p).y);
 static void Main(string[] files){
  path=File.ReadAllLines(files[0]).Select(l=>l.Split(' ').Select(n=>float.Parse(n,CultureInfo.InvariantCulture)).ToArray()).Select(v=>new UnityEngine.Vector3(v[0],v[1],v[2])).ToList();
  Is("the way of Attack has 33 frames",path.Count==33);
  foreach(var rate in new[]{20f,30f,60f,144f}){
   Start(rate);var f=Make("fighter",0,true);var e=Make("Enemy",1.5f,false);Wake();Run(0.5f);var eh=Of<FighterHit>(e);float at=0,time=0;
   Press(k=>k.spaceKey);Run(2,()=>{time+=1/rate;if(at==0&&eh.health<3)at=time;});
   Is($"{rate} pictures: one blow takes 1, at frame {1+at*24:0.0}",eh.health==2&&1+at*24>=12&&1+at*24<15.5);
   Is($"{rate} pictures: the enemy plays Hit once and nobody else does",Of<UnityEngine.Animator>(e).played.Count(p=>p=="Hit")==1&&!Of<UnityEngine.Animator>(f).played.Contains("Hit"));
   float low=0;Press(k=>k.spaceKey);Run(2);Press(k=>k.spaceKey);Run(2.5f,()=>low=Math.Min(low,Lowest(e)));
   Is($"{rate} pictures: it does not sink into the floor on the way down, {low*100:0.0} cm",low>-0.01f);
   var up=e.transform.rotation*new UnityEngine.Vector3(0,1,0);
   Is($"{rate} pictures: after three blows it lies on its back, away from the fighter, and is quiet",eh.health==0&&up.z>0.99f&&Math.Abs(e.transform.position.y-Back)<0.001f&&!Of<UnityEngine.Animator>(e).enabled&&!Of<UnityEngine.CapsuleCollider>(e).enabled);
   Press(k=>k.spaceKey);Run(2);Is($"{rate} pictures: a fourth blow does nothing",eh.health==0&&UnityEngine.Debug.log.Count==3&&UnityEngine.Debug.log[0]=="Enemy was hit. Health: 2");}
  {Start();var f=Make("fighter",0,true);var e=Make("Enemy",1.5f,false);Wake();Press(k=>k.fKey);var k2=UnityEngine.InputSystem.Keyboard.current;k2.wKey.isPressed=true;Run(1.2f);
   Is("Heavy takes 2",Of<FighterHit>(e).health==1);Is("while Heavy plays, W does not walk, not even in the picture in which F goes down",f.transform.position.z==0);Is("F does nothing at the enemy",!Of<UnityEngine.Animator>(e).played.Contains("Heavy"));
   Run(1);k2.wKey.isPressed=false;Is("after it, W walks again",f.transform.position.z>0.1f);
   Press(k=>k.spaceKey);Run(0.2f);Press(k=>k.fKey);Run(0.4f);Is("F does not stop an Attack",Of<UnityEngine.Animator>(f).played.Count(p=>p=="Heavy")==1);}
  {Start();Make("fighter",0,true);var e=Make("Enemy",3,false);Wake();Press(k=>k.spaceKey);Run(2);Is("an enemy 3 m away is not hit",Of<FighterHit>(e).health==3);}
  {Start();Make("fighter",0,true);var e=Make("Enemy",1.5f,false);var o=Make("Other",1.6f,false);Wake();Press(k=>k.spaceKey);Run(2);Is("one blow hits two enemies",Of<FighterHit>(e).health==2&&Of<FighterHit>(o).health==2);}
  {Start();Make("fighter",0,true,false);Make("Enemy",1.5f,false);Wake();Press(k=>k.spaceKey);Run(2);Is("without a Hit Point there is one warning, and no error",UnityEngine.Debug.log.Count==1&&UnityEngine.Debug.log[0].StartsWith("warning: fighter has no Hit Point"));}
  {Start();var f=Make("fighter",0,true);Call(Of<FighterHit>(f),"OnDrawGizmosSelected");Is("the red ball is there before the game runs",UnityEngine.Gizmos.balls==1);}
  {Start();var f=Make("fighter",0,true);Wake();Of<FighterHit>(f).TakeHit(3);Run(2);Press(k=>k.spaceKey);UnityEngine.InputSystem.Keyboard.current.wKey.isPressed=true;Run(1);UnityEngine.InputSystem.Keyboard.current.wKey.isPressed=false;Is("a beaten fighter does not walk and does not strike",f.transform.position.z==0&&!Of<UnityEngine.Animator>(f).played.Contains("Attack"));}
 }}
