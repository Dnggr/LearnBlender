using UnityEngine;
using UnityEngine.InputSystem;

// Blearn, lesson 8-04. Put this on the fighter in the scene.
// W, A, S, D: walk. Space: attack. H: test the hit.
//
// The Animator Controller needs
//   the states     Idle, Walk, Attack, Hit
//   the parameters Walking (Bool), Attack (Trigger), Hit (Trigger)
//
// With the component Character Controller it also stops at walls and walks up hills (end of lesson 9-08).
// Then the ground needs a collider, or the fighter falls.
[RequireComponent(typeof(Animator))]
public class FighterMove : MonoBehaviour
{
    [Tooltip("Meters in one second. If the feet slide over the floor, change this.")]
    public float speed = 1.2f;

    [Tooltip("Degrees in one second, when the fighter turns.")]
    public float turnSpeed = 540f;

    Animator animator;
    CharacterController body;

    void Awake()
    {
        animator = GetComponent<Animator>();
        body = GetComponent<CharacterController>();
        // The clips walk on the spot, and this script moves the fighter.
        animator.applyRootMotion = false;
    }

    void Update()
    {
        Keyboard keyboard = Keyboard.current;
        if (keyboard == null) return;

        bool hit = Plays("Hit");
        bool busy = hit || Plays("Attack");

        // A hit can stop an attack. An attack can stop nothing.
        if (keyboard.hKey.wasPressedThisFrame && !hit)
        {
            animator.SetTrigger("Hit");
            busy = true;
        }
        else if (keyboard.spaceKey.wasPressedThisFrame && !busy)
        {
            animator.SetTrigger("Attack");
            busy = true;
        }

        Vector3 way = Vector3.zero;
        if (keyboard.wKey.isPressed) way += Vector3.forward;
        if (keyboard.sKey.isPressed) way += Vector3.back;
        if (keyboard.dKey.isPressed) way += Vector3.right;
        if (keyboard.aKey.isPressed) way += Vector3.left;

        bool walking = way != Vector3.zero && !busy;
        animator.SetBool("Walking", walking);
        // Without this, two keys together would be faster than one.
        way = way.normalized;
        // SimpleMove counts the time itself and pulls the fighter down. So it runs while the fighter stands, too.
        if (body != null) body.SimpleMove(walking ? way * speed : Vector3.zero);
        if (!walking) return;

        if (body == null) transform.position += way * speed * Time.deltaTime;
        transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(way), turnSpeed * Time.deltaTime);
    }

    // True while this state plays, and also while the Animator blends into it.
    bool Plays(string state)
    {
        return animator.GetCurrentAnimatorStateInfo(0).IsName(state) || animator.GetNextAnimatorStateInfo(0).IsName(state);
    }
}
