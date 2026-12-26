// Runs FighterMove.cs of lesson 8-04 without Unity: small stand-ins for Unity's classes, and an Animator with the arrows
// that the last picture of the lesson shows. It proves the logic of the script, not that Unity takes it. With Mono installed:
//   mcs -out:/tmp/test.exe solutions/unity/FighterMoveTest.cs lessons/assets/8-04-fighter-in-unity/FighterMove.cs && mono /tmp/test.exe lessons/8-04-fighter-in-unity.json
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Text.RegularExpressions;
namespace UnityEngine {
 public class TooltipAttribute:Attribute{public TooltipAttribute(string s){}}
 public class RequireComponent:Attribute{public RequireComponent(Type t){}}
 public struct Vector3{public float x,y,z;public Vector3(float a,float b,float c){x=a;y=b;z=c;}
  public static Vector3 zero=>new Vector3(0,0,0);public static Vector3 forward=>new Vector3(0,0,1);public static Vector3 back=>new Vector3(0,0,-1);public static Vector3 right=>new Vector3(1,0,0);public static Vector3 left=>new Vector3(-1,0,0);
  public static Vector3 operator+(Vector3 a,Vector3 b)=>new Vector3(a.x+b.x,a.y+b.y,a.z+b.z);public static Vector3 operator*(Vector3 a,float f)=>new Vector3(a.x*f,a.y*f,a.z*f);
  public static bool operator==(Vector3 a,Vector3 b)=>a.x==b.x&&a.y==b.y&&a.z==b.z;public static bool operator!=(Vector3 a,Vector3 b)=>!(a==b);public override bool Equals(object o)=>false;public override int GetHashCode()=>0;
  public float magnitude=>(float)Math.Sqrt(x*x+y*y+z*z);public Vector3 normalized{get{var m=magnitude;return m>0?this*(1/m):zero;}}}
 public struct Quaternion{public float yaw;public static Quaternion LookRotation(Vector3 v)=>new Quaternion{yaw=(float)(Math.Atan2(v.x,v.z)*180/Math.PI)};
  public static Quaternion RotateTowards(Quaternion a,Quaternion b,float d){float t=((b.yaw-a.yaw)%360+540)%360-180;return new Quaternion{yaw=a.yaw+Math.Max(-d,Math.Min(d,t))};}}
 public class Transform{public Vector3 position;public Quaternion rotation;}
 public static class Time{public static float deltaTime=0.02f;}
 public struct AnimatorStateInfo{public string n;public bool IsName(string s)=>n==s;}
 // The controller of the lesson. The arrows of Any State come first, and at the end of a clip those with an exit time. A blend takes 0.1 s.
 public class Animator{public bool applyRootMotion=true;public string now="Idle",next=null;float t,b;public HashSet<string> on=new HashSet<string>();public List<string> log=new List<string>();
  static readonly Dictionary<string,float> Ends=new Dictionary<string,float>{{"Attack",1.2f},{"Hit",0.5f}};
  // An arrow is one line in the lesson: from, to, and what it has of when, is and exit.
  public static List<Match> arrows;
  public void SetTrigger(string s)=>on.Add(s);public void SetBool(string s,bool v){if(v)on.Add(s);else on.Remove(s);}
  public AnimatorStateInfo GetCurrentAnimatorStateInfo(int l)=>new AnimatorStateInfo{n=now};public AnimatorStateInfo GetNextAnimatorStateInfo(int l)=>new AnimatorStateInfo{n=next};
  void Go(string s){next=s;b=0;log.Add(s);}
  public void Step(){t+=0.02f;if(next!=null){b+=0.02f;if(b>=0.1f){now=next;next=null;t=b;}return;}
   foreach(var a in arrows.OrderBy(a=>a.Groups["from"].Value!="Any State")){string from=a.Groups["from"].Value,when=a.Groups["when"].Value,must=a.Groups["is"].Value;
    if(from!="Any State"&&from!=now||a.Groups["exit"].Success&&!(Ends.ContainsKey(now)&&t>Ends[now])||when!=""&&on.Contains(when)!=(must!="false"))continue;
    if(must=="")on.Remove(when);
    Go(a.Groups["to"].Value);return;}}}
 public class CharacterController{public Vector3 last;public int calls;public bool SimpleMove(Vector3 v){last=v;calls++;return true;}}
 public class MonoBehaviour{public Transform transform=new Transform();public Animator a=new Animator();public CharacterController c;public T GetComponent<T>() where T:class=>a as T??c as T;}
}
namespace UnityEngine.InputSystem{public class Key{public bool isPressed,wasPressedThisFrame;}
 public class Keyboard{public static Keyboard current;public Key wKey=new Key(),aKey=new Key(),sKey=new Key(),dKey=new Key(),hKey=new Key(),spaceKey=new Key();}}
class Test{static void Is(string w,bool ok){Console.WriteLine((ok?"ok   ":"FAIL ")+w);if(!ok)Environment.ExitCode=1;}
 static void Main(string[] files){
  var lesson=File.ReadAllText(files[0]);
  UnityEngine.Animator.arrows=Regex.Matches(lesson.Substring(lesson.LastIndexOf("\"animator\"")),"\"from\": \"(?<from>[^\"]+)\", \"to\": \"(?<to>[^\"]+)\"(, \"when\": \"(?<when>[^\"]+)\")?(, \"is\": (?<is>true|false))?(?<exit>, \"exit\": true)?").Cast<Match>().ToList();
  Is("six arrows in the last picture",UnityEngine.Animator.arrows.Count==6);
  var f=new FighterMove();var T=typeof(FighterMove);var P=System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance;
  T.GetMethod("Awake",P).Invoke(f,null);var u=T.GetMethod("Update",P);Is("root motion is off",!f.a.applyRootMotion);
  Action<int> run=n=>{for(int i=0;i<n;i++){u.Invoke(f,null);f.a.Step();var q=UnityEngine.InputSystem.Keyboard.current;if(q!=null)q.spaceKey.wasPressedThisFrame=q.hKey.wasPressedThisFrame=false;}};
  run(1);Is("no keyboard, no error",f.transform.position.magnitude==0);
  var k=UnityEngine.InputSystem.Keyboard.current=new UnityEngine.InputSystem.Keyboard();
  k.wKey.isPressed=true;run(50);Is("W for one second: 1.2 m to the front",Math.Abs(f.transform.position.z-1.2f)<0.001&&f.a.now=="Walk");
  k.dKey.isPressed=true;var from=f.transform.position;run(50);var d=new UnityEngine.Vector3(f.transform.position.x-from.x,0,f.transform.position.z-from.z);Is("W and D are not faster, and it turns by 45",Math.Abs(d.magnitude-1.2f)<0.001&&Math.Abs(f.transform.rotation.yaw-45)<0.01);
  f.a.log.Clear();k.spaceKey.wasPressedThisFrame=true;from=f.transform.position;run(3);k.spaceKey.wasPressedThisFrame=true;run(20);k.spaceKey.wasPressedThisFrame=true;run(20);Is("one attack from three presses, on the spot",string.Join(",",f.a.log)=="Attack"&&f.transform.position==from);
  k.hKey.wasPressedThisFrame=true;run(8);Is("a hit stops the attack",f.a.now=="Hit");k.spaceKey.wasPressedThisFrame=true;run(60);Is("after the hit it walks on, with no late attack",string.Join(",",f.a.log)=="Attack,Hit,Idle,Walk");
  k.wKey.isPressed=k.dKey.isPressed=false;run(20);from=f.transform.position;run(20);Is("no key: it stands in Idle",f.a.now=="Idle"&&f.transform.position==from);
  var c=f.c=new UnityEngine.CharacterController();T.GetMethod("Awake",P).Invoke(f,null);k.wKey.isPressed=k.dKey.isPressed=true;from=f.transform.position;run(50);
  Is("with a Character Controller, that one moves it, at 1.2 m in one second",f.transform.position==from&&c.calls==50&&Math.Abs(c.last.magnitude-1.2f)<0.001);
  k.wKey.isPressed=k.dKey.isPressed=false;run(20);Is("it is still pulled down while it stands",c.calls==70&&c.last.magnitude==0);}}
