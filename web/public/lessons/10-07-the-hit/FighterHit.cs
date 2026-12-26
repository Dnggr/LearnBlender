using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

// Blearn, lesson 10-07. Put this on every fighter in the scene: on yours, and on each enemy.
// An enemy needs a Capsule Collider too, or the sword finds nothing.
//
// Attack plays with Space, as before. F plays the clip Heavy, once your Animator Controller has
//   the state     Heavy
//   the parameter Heavy (Trigger)
// The -1 lets it run before FighterMove in each picture. So F can stop the walk at once.
[DefaultExecutionOrder(-1)]
[RequireComponent(typeof(Animator))]
public class FighterHit : MonoBehaviour
{
    [Tooltip("The frame in Blender in which Attack hits.")]
    public float hitFrame = 12f;

    [Tooltip("The frame in Blender in which Heavy hits.")]
    public float heavyHitFrame = 16f;

    [Tooltip("How big the ball round Hit Point is, in meters. As Size of the empty in Blender.")]
    public float reach = 0.3f;

    [Tooltip("How many hits it takes. Heavy counts as two.")]
    public int health = 3;

    // Frame Rate in Blender.
    const float FramesPerSecond = 24f;
    // The sword still cuts for so many frames after the hit frame.
    const float CutsFor = 3f;
    // How fast a beaten fighter falls, in degrees in one second, and how thick it is behind its middle, in meters.
    const float FallSpeed = 150f;
    const float LiesAt = 0.32f;

    Animator animator;
    FighterMove move;
    Transform hitPoint;
    Quaternion lying;
    float floor;
    // Who was hit by this blow already. One blow counts once.
    readonly HashSet<FighterHit> struck = new HashSet<FighterHit>();

    void Awake()
    {
        animator = GetComponent<Animator>();
        // Only the fighter that you steer has this one.
        move = GetComponent<FighterMove>();
        hitPoint = Find("Hit Point");
        if (hitPoint == null) Debug.LogWarning(name + " has no Hit Point. Export it from Blender with Empty turned on.", this);
    }

    void Update()
    {
        if (health <= 0)
        {
            Fall();
            return;
        }
        if (move != null) HeavyAttack();
        if (hitPoint == null) return;

        // While no sword cuts, the next blow may hit everybody again.
        if (Cuts("Attack", hitFrame)) Strike(1);
        else if (Cuts("Heavy", heavyHitFrame)) Strike(2);
        else struck.Clear();
    }

    // Everybody whose collider is in the ball round Hit Point is hit.
    void Strike(int damage)
    {
        foreach (Collider found in Physics.OverlapSphere(hitPoint.position, reach))
        {
            FighterHit other = found.GetComponentInParent<FighterHit>();
            if (other != null && other != this && struck.Add(other)) other.TakeHit(damage);
        }
    }

    public void TakeHit(int damage)
    {
        if (health <= 0) return;
        health -= damage;
        animator.SetTrigger("Hit");
        Debug.Log(name + " was hit. Health: " + Mathf.Max(health, 0), this);
        if (health > 0) return;

        // Beaten. No more keys, and no sword finds it any more.
        if (move != null) move.enabled = false;
        foreach (Collider own in GetComponentsInChildren<Collider>()) own.enabled = false;
        lying = transform.rotation * Quaternion.Euler(-90f, 0f, 0f);
        floor = transform.position.y;
    }

    void Fall()
    {
        if (!animator.enabled) return;
        transform.rotation = Quaternion.RotateTowards(transform.rotation, lying, FallSpeed * Time.deltaTime);
        // It turns round its feet. So it must go up a little, or its back would sink into the floor.
        float fallen = 90f - Quaternion.Angle(transform.rotation, lying);
        Vector3 place = transform.position;
        place.y = floor + LiesAt * Mathf.Sin(fallen * Mathf.Deg2Rad);
        transform.position = place;
        // It lies, so it must not breathe any more.
        if (Quaternion.Angle(transform.rotation, lying) < 0.1f) animator.enabled = false;
    }

    // FighterMove knows only Attack. So it waits while Heavy plays.
    void HeavyAttack()
    {
        bool heavy = FrameOf("Heavy") > 0f;
        Keyboard keyboard = Keyboard.current;
        if (keyboard != null && keyboard.fKey.wasPressedThisFrame && !heavy && FrameOf("Attack") == 0f && FrameOf("Hit") == 0f)
        {
            animator.SetTrigger("Heavy");
            heavy = true;
        }
        move.enabled = !heavy;
        if (heavy) animator.SetBool("Walking", false);
    }

    bool Cuts(string state, float from)
    {
        float frame = FrameOf(state);
        return frame >= from && frame <= from + CutsFor;
    }

    // Which frame of Blender this state shows now, or 0 when it does not play. The first frame of a clip is 1.
    float FrameOf(string state)
    {
        AnimatorStateInfo info = animator.GetNextAnimatorStateInfo(0);
        if (!info.IsName(state)) info = animator.GetCurrentAnimatorStateInfo(0);
        return info.IsName(state) ? 1f + info.normalizedTime * info.length * FramesPerSecond : 0f;
    }

    Transform Find(string wanted)
    {
        foreach (Transform part in GetComponentsInChildren<Transform>())
            if (part.name == wanted) return part;
        return null;
    }

    // The red ball in the Scene window, when the fighter is selected.
    void OnDrawGizmosSelected()
    {
        Transform point = hitPoint != null ? hitPoint : Find("Hit Point");
        if (point == null) return;
        Gizmos.color = Color.red;
        Gizmos.DrawWireSphere(point.position, reach);
    }
}
