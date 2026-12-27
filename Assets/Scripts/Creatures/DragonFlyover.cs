using UnityEngine;

/// <summary>
/// A dragon flies over the visitor once per ride: it comes from behind, passes high overhead with a roar and flies on
/// ahead, climbing away. It starts after a few golden rings have been collected, and again after the operator resets
/// the ride for the next visitor. Up to the moment it has passed overhead the path is laid out around the visitor and
/// moves with them, so it works on every level and at any speed; after that it flies on by itself through the world,
/// faster than the visitor, so it really goes away. It only appears and disappears where the visitor cannot see it:
/// out of view, or so far off that it is a speck. The visitor's own movement is never touched.
/// </summary>
public class DragonFlyover : MonoBehaviour
{
    [Header("When")]
    [Tooltip("The flyover starts once this many rings have been collected.")]
    [Min(0)] public int afterRings = 3;
    [Tooltip("Parent of the golden rings. Collected rings disappear from under it; a reset puts them back.")]
    public Transform rings;
    [Tooltip("Starts the flyover by hand, for testing or for the operator.")]
    public KeyCode testKey = KeyCode.Y;

    [Header("Path, in metres around the visitor (x right, y up, z ahead)")]
    public Vector3 start = new Vector3(35f, 48f, -170f);
    public Vector3 control1 = new Vector3(10f, 30f, -45f);
    public Vector3 control2 = new Vector3(-8f, 30f, 55f);
    public Vector3 end = new Vector3(-70f, 70f, 280f);
    [Tooltip("Seconds from start to end of the path.")]
    [Min(3f)] public float duration = 14f;
    [Tooltip("Never closer than this above whatever is below the dragon (castle, cliffs, ground).")]
    [Min(5f)] public float clearance = 22f;
    [Range(0f, 60f)] public float maxBank = 35f;
    [Tooltip("Fraction of the path after which the dragon stops following the visitor and flies on by itself.")]
    [Range(0.3f, 0.9f)] public float releaseAt = 0.5f;
    [Tooltip("Speed it flies away at, in m/s; always at least this much faster than the visitor.")]
    [Min(5f)] public float awaySpeed = 45f;
    [Min(0f)] public float fasterThanVisitor = 15f;
    [Tooltip("Hides once it is this far away even if the visitor still looks at it (a 23 m dragon is a dot there).")]
    [Min(100f)] public float vanishDistance = 900f;
    [Tooltip("Hides once it has been out of the visitor's view for this long.")]
    [Min(0.1f)] public float outOfViewTime = 1.0f;

    [Header("Look and sound")]
    public Transform model;
    public Animator animator;
    public AudioSource voice;
    public AudioClip roar, whoosh;
    [Tooltip("Wing beats; one is picked at random each beat so they never sound looped.")]
    public AudioClip[] flaps;
    [Range(0f, 1f)] public float roarVolume = 1f;
    [Range(0f, 1f)] public float flapVolume = 0.8f;
    [Tooltip("Where in the Fly clip each flap sound starts. Hogwarts dragon: wings top at 0, sweep down fastest at 0.28; the sound peaks 0.25 s in.")]
    [Range(0f, 1f)] public float flapPhase = 0.17f;
    [Range(0f, 1f)] public float whooshVolume = 0.7f;
    [Tooltip("Fraction of the path at which the whoosh starts; it swells 1.3 s later, as the dragon is overhead.")]
    [Range(0f, 1f)] public float whooshAt = 0.3f;
    [Tooltip("Fraction of the path at which it roars; 0.3 is just before it passes overhead.")]
    [Range(0f, 1f)] public float roarAt = 0.28f;
    [Tooltip("Mutes with the other flight sounds when Flight Audio is muted (O).")]
    public FlightAudio flightAudio;

    Transform eye;
    Vector3 frameRight, frameForward;
    float t = -1f, lift, lastCycle, unseen;
    bool waiting, released;
    Vector3 freeVel, lastEye;
    float visitorSpeed;
    Renderer[] bodies;
    int ringsMost;
    bool armed = true, roared, whooshed, gliding;
    Vector3 lastPos, lastVel;

    float bank, bankVel, liftVel; Vector3 lastFlat;
    static readonly int FlyHash = Animator.StringToHash("Fly"), GlideHash = Animator.StringToHash("Glide");

    void Start()
    {
        if (model != null) model.gameObject.SetActive(false);
        ringsMost = CountRings();
    }

    int CountRings()
    {
        if (rings == null) return 0;
        int n = 0;
        foreach (Transform r in rings) if (r.gameObject.activeInHierarchy) n++;
        return n;
    }

    /// <summary>Starts the flyover now, unless one is already flying.</summary>
    public void Fly()
    {
        if (t >= 0f || waiting || model == null) return;
        eye = Camera.main != null ? Camera.main.transform : null;
        if (eye == null) return;
        waiting = true;   // starts as soon as its first point is out of the visitor's view
        TryStart();
    }

    void TryStart()
    {
        // lay the path out along where the visitor is heading
        var heading = Vector3.ProjectOnPlane(eye.forward, Vector3.up);
        if (heading.sqrMagnitude < 1e-4f) heading = Vector3.forward;
        frameForward = heading.normalized;
        frameRight = Vector3.Cross(Vector3.up, frameForward);
        var first = PathPoint(0f);
        if (InView(new Bounds(first, Vector3.one * 30f))) return;   // try again next frame
        waiting = false;
        t = 0f; bank = 0f; bankVel = 0f; liftVel = 0f; lastFlat = Vector3.zero; roared = false; whooshed = false; gliding = false; released = false; lift = 0f; lastCycle = 0f; unseen = 0f;
        model.gameObject.SetActive(true);
        if (bodies == null || bodies.Length == 0) bodies = model.GetComponentsInChildren<Renderer>(true);
        lastPos = first; lastVel = (PathPoint(0.01f) - first) / (0.01f * duration); lastEye = eye.position;
        model.SetPositionAndRotation(lastPos, Quaternion.LookRotation(lastVel.normalized, Vector3.up));
        if (animator != null) animator.Play(FlyHash, 0, 0f);
    }

    void Update()
    {
        if (Input.GetKeyDown(testKey)) Fly();

        int n = CountRings();
        if (n > ringsMost) ringsMost = n;
        if (n >= ringsMost && ringsMost > 0 && t < 0f) armed = true;          // all rings back: a new visitor
        if (armed && ringsMost > 0 && ringsMost - n >= afterRings) { armed = false; Fly(); }

        if (waiting) { if (eye == null) waiting = false; else TryStart(); }
        if (t < 0f) return;
        if (eye == null) { Stop(); return; }
        float dt = Mathf.Max(Time.deltaTime, 1e-4f);
        visitorSpeed = Mathf.Lerp(visitorSpeed, (eye.position - lastEye).magnitude / dt, 1f - Mathf.Exp(-dt * 2f));
        lastEye = eye.position;
        t += Time.deltaTime / duration;

        Vector3 pos;
        if (t < releaseAt) pos = PathPoint(t);
        else
        {
            // on its own: keeps its heading, climbs gently and pulls away from the visitor
            if (!released) { released = true; freeVel = lastVel; }
            float want = Mathf.Max(awaySpeed, visitorSpeed + fasterThanVisitor);
            var flat = Vector3.ProjectOnPlane(freeVel, Vector3.up);
            if (flat.sqrMagnitude < 1f) flat = frameForward;
            flat = flat.normalized * Mathf.MoveTowards(flat.magnitude, want, 8f * dt);
            freeVel = flat + Vector3.up * Mathf.MoveTowards(freeVel.y, 7f, 3f * dt);
            pos = lastPos - Vector3.up * lift + freeVel * dt;

            // gone only when the visitor cannot see it go
            float far = (pos - eye.position).magnitude;
            unseen = InView(BodyBounds()) ? 0f : unseen + dt;
            if (unseen >= outOfViewTime || far >= vanishDistance) { Stop(); return; }
        }
        // keep clear of the castle and the hills below
        float need = Mathf.Max(0f, GroundBelow(pos) + clearance - pos.y);
        // climbs smoothly over rising ground (a heavy animal does not hop), and eases back down slowly
        lift = Mathf.SmoothDamp(lift, need, ref liftVel, need > lift ? 0.7f : 3f, Mathf.Infinity, dt);
        if (lift < need - 8f) lift = need - 8f;   // never closer than clearance - 8 m to the ground
        pos.y += lift;

        var vel = (pos - lastPos) / dt;
        lastVel = Vector3.Lerp(lastVel, vel, 1f - Mathf.Exp(-dt * 3f));   // heading follows the smoothed flight, not frame noise
        var fwd = lastVel.sqrMagnitude > 1f ? lastVel.normalized : model.forward;
        // bank by how fast it is turning, and pitch with the climb, both eased so the body rolls like something heavy
        var flatFwd = Vector3.ProjectOnPlane(fwd, Vector3.up);
        float turn = lastFlat.sqrMagnitude > 1e-4f && flatFwd.sqrMagnitude > 1e-4f ? Vector3.SignedAngle(lastFlat, flatFwd, Vector3.up) / dt : 0f;
        if (flatFwd.sqrMagnitude > 1e-4f) lastFlat = flatFwd;
        bank = Mathf.SmoothDamp(bank, Mathf.Clamp(-turn * 1.5f, -maxBank, maxBank), ref bankVel, 0.8f, Mathf.Infinity, dt);
        var flatDir = flatFwd.sqrMagnitude > 1e-4f ? flatFwd.normalized : model.forward;
        float climb = Mathf.Clamp(Mathf.Atan2(fwd.y, Mathf.Max(0.01f, flatFwd.magnitude)) * Mathf.Rad2Deg, -20f, 20f);
        var rot = Quaternion.LookRotation(flatDir, Vector3.up) * Quaternion.Euler(-climb, 0f, bank);
        model.SetPositionAndRotation(pos, Quaternion.Slerp(model.rotation, rot, 1f - Mathf.Exp(-dt * 2.5f)));
        lastPos = pos;

        // glide for the middle stretch, flap the rest, then glide in long stretches as it goes
        bool glide = (t > 0.45f && t < 0.68f) || (t > 1.1f && Mathf.Repeat(t, 0.6f) > 0.35f);
        if (animator != null && glide != gliding) { animator.CrossFadeInFixedTime(glide ? GlideHash : FlyHash, 1.2f); gliding = glide; }

        bool muted = flightAudio != null && flightAudio.mute;
        float master = flightAudio != null ? flightAudio.masterVolume : 1f;
        if (voice != null && !muted)
        {
            voice.transform.position = pos;
            if (!roared && t >= roarAt) { roared = true; if (roar != null) voice.PlayOneShot(roar, roarVolume * master); }
            if (!whooshed && t >= whooshAt) { whooshed = true; if (whoosh != null) voice.PlayOneShot(whoosh, whooshVolume * master); }
            if (!gliding && animator != null && flaps != null && flaps.Length > 0)
            {
                var st = animator.GetCurrentAnimatorStateInfo(0);
                float cycle = st.normalizedTime;
                // the clips peak 0.25 s in, so they start a little before the fastest part of the downstroke
                if (Mathf.Floor(cycle - flapPhase) > Mathf.Floor(lastCycle - flapPhase))
                {
                    var clip = flaps[Random.Range(0, flaps.Length)];
                    if (clip != null) voice.PlayOneShot(clip, flapVolume * master * Random.Range(0.85f, 1f));
                }
                lastCycle = cycle;
            }
        }
    }

    /// <summary>Editor previews: puts the dragon where it would be at fraction u of the path, seen from eyeT. No animation or sound.</summary>
    public Vector3 Preview(Transform eyeT, float u)
    {
        eye = eyeT;
        var heading = Vector3.ProjectOnPlane(eye.forward, Vector3.up).normalized;
        frameForward = heading; frameRight = Vector3.Cross(Vector3.up, heading);
        var p = PathPoint(u); var q = PathPoint(Mathf.Min(1f, u + 0.01f));
        float up = Mathf.Max(0f, GroundBelow(p) + clearance - p.y);
        p.y += up; q.y += up;
        model.gameObject.SetActive(true);
        model.SetPositionAndRotation(p, Quaternion.LookRotation(q - p, Vector3.up));
        eye = null;
        return p;
    }

    Vector3 PathPoint(float u)
    {
        float a = 1f - u;
        var local = a * a * a * start + 3f * a * a * u * control1 + 3f * a * u * u * control2 + u * u * u * end;
        var origin = eye != null ? eye.position : transform.position;
        return origin + frameRight * local.x + Vector3.up * local.y + frameForward * local.z;
    }

    static float GroundBelow(Vector3 p)
    {
        float h = float.NegativeInfinity;
        var terrain = Terrain.activeTerrain;
        if (terrain != null) h = terrain.SampleHeight(p) + terrain.transform.position.y;
        if (Physics.Raycast(new Vector3(p.x, p.y + 300f, p.z), Vector3.down, out var hit, 600f, ~0, QueryTriggerInteraction.Ignore))
            h = Mathf.Max(h, hit.point.y);
        return h;
    }

    Bounds BodyBounds()
    {
        var b = new Bounds(model.position, Vector3.one * 25f);
        if (bodies != null) foreach (var r in bodies) if (r != null && r.enabled) b.Encapsulate(r.bounds);
        b.Expand(10f);   // a little margin: the edge of a headset's view is wider than the camera's
        return b;
    }

    bool InView(Bounds b)
    {
        var cam = Camera.main;
        if (cam == null) return false;
        return GeometryUtility.TestPlanesAABB(GeometryUtility.CalculateFrustumPlanes(cam), b);
    }

    void Stop()
    {
        t = -1f; waiting = false;
        if (model != null) model.gameObject.SetActive(false);
    }
}
