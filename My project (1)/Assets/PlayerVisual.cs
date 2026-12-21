using UnityEngine;

[DefaultExecutionOrder(20)]
public class PlayerVisual : MonoBehaviour
{
    public float walkSwing = 28f;
    public float walkCycleSpeed = 9f;
    public float idleSway = 2.2f;
    public float idleBreath = 1.65f;
    public float coatSway = 11f;

    Transform visualRoot;
    Transform torsoPivot;
    Transform headPivot;
    Transform leftArm;
    Transform rightArm;
    Transform leftLeg;
    Transform rightLeg;
    Transform coatTailL;
    Transform coatTailR;
    Transform coatTailBack;
    Renderer[] renderers;
    CharacterController controller;
    PlayerMovement movement;
    PlayerCamera playerCamera;
    float walkTime;
    bool built;

    public Transform CharacterRoot { get { return visualRoot; } }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Bootstrap()
    {
        PlayerMovement player = FindFirstObjectByType<PlayerMovement>();
        if (player == null) return;
        if (player.GetComponent<PlayerVisual>() == null)
            player.gameObject.AddComponent<PlayerVisual>();
    }

    void Awake()
    {
        controller = GetComponent<CharacterController>();
        movement = GetComponent<PlayerMovement>();
        playerCamera = GetComponent<PlayerCamera>();
        Build();
        ApplyVisibility();
    }

    void LateUpdate()
    {
        if (!built) return;
        if (playerCamera == null)
            playerCamera = GetComponent<PlayerCamera>();

        ApplyVisibility();
        Animate();
    }

    // Тіло збирається з примітивів, колайдери одразу знімаємо.
    void Build()
    {
        if (built) return;

        Transform existing = transform.Find("CharacterVisual");
        if (existing != null)
            Destroy(existing.gameObject);

        visualRoot = NewEmpty("CharacterVisual", transform).transform;

        Material coat = MakeMat(new Color(0.07f, 0.07f, 0.09f, 1f), 0.16f, 0f);
        Material coatDark = MakeMat(new Color(0.04f, 0.04f, 0.05f, 1f), 0.12f, 0f);
        Material shirt = MakeMat(new Color(0.78f, 0.74f, 0.68f, 1f), 0.18f, 0f);
        Material pants = MakeMat(new Color(0.10f, 0.10f, 0.12f, 1f), 0.14f, 0f);
        Material leather = MakeMat(new Color(0.09f, 0.07f, 0.06f, 1f), 0.28f, 0.04f);
        Material boots = MakeMat(new Color(0.06f, 0.05f, 0.05f, 1f), 0.26f, 0.05f);
        Material sole = MakeMat(new Color(0.03f, 0.03f, 0.03f, 1f), 0.12f, 0f);
        Material gloves = MakeMat(new Color(0.08f, 0.07f, 0.07f, 1f), 0.24f, 0.03f);
        Material skin = MakeMat(new Color(0.86f, 0.71f, 0.60f, 1f), 0.32f, 0f);
        Material hair = MakeMat(new Color(0.04f, 0.04f, 0.05f, 1f), 0.22f, 0f);
        Material brow = MakeMat(new Color(0.08f, 0.07f, 0.07f, 1f), 0.18f, 0f);
        Material eyeWhite = MakeMat(new Color(0.94f, 0.94f, 0.95f, 1f), 0.55f, 0f);
        Material iris = MakeMat(new Color(0.16f, 0.28f, 0.42f, 1f), 0.62f, 0.08f);
        Material pupil = MakeMat(new Color(0.05f, 0.06f, 0.08f, 1f), 0.58f, 0f);
        Material highlight = MakeMat(new Color(0.98f, 0.98f, 1f, 1f), 0.82f, 0f);
        Material mouth = MakeMat(new Color(0.62f, 0.38f, 0.36f, 1f), 0.28f, 0f);
        Material collar = MakeMat(new Color(0.12f, 0.12f, 0.14f, 1f), 0.18f, 0f);
        Material metal = MakeMat(new Color(0.72f, 0.74f, 0.78f, 1f), 0.74f, 0.86f);
        Material strap = MakeMat(new Color(0.18f, 0.18f, 0.20f, 1f), 0.34f, 0.18f);

        torsoPivot = NewEmpty("TorsoPivot", visualRoot).transform;

        // Темне пальто поверх світлої сорочки, ремінь і діагональний ремінь.
        MakePart("Undershirt", PrimitiveType.Cube, torsoPivot, new Vector3(0f, 0.20f, 0.04f), new Vector3(0.22f, 0.34f, 0.16f), shirt);
        MakePart("Coat", PrimitiveType.Cube, torsoPivot, new Vector3(0f, 0.16f, 0f), new Vector3(0.44f, 0.52f, 0.26f), coat);
        MakePart("CoatChest", PrimitiveType.Cube, torsoPivot, new Vector3(0f, 0.28f, 0.02f), new Vector3(0.40f, 0.28f, 0.24f), coat);
        MakePart("CoatHip", PrimitiveType.Cube, torsoPivot, new Vector3(0f, -0.10f, 0.01f), new Vector3(0.46f, 0.16f, 0.28f), coatDark);
        MakePart("ShirtPlacket", PrimitiveType.Cube, torsoPivot, new Vector3(0f, 0.30f, 0.125f), new Vector3(0.08f, 0.22f, 0.03f), shirt);

        MakePart("Collar", PrimitiveType.Cube, torsoPivot, new Vector3(0f, 0.48f, 0.01f), new Vector3(0.26f, 0.08f, 0.22f), collar);
        MakePart("CollarL", PrimitiveType.Cube, torsoPivot, new Vector3(-0.10f, 0.50f, 0.06f), Quaternion.Euler(-12f, 18f, -18f), new Vector3(0.10f, 0.12f, 0.06f), collar);
        MakePart("CollarR", PrimitiveType.Cube, torsoPivot, new Vector3(0.10f, 0.50f, 0.06f), Quaternion.Euler(-12f, -18f, 18f), new Vector3(0.10f, 0.12f, 0.06f), collar);
        MakePart("LapelL", PrimitiveType.Cube, torsoPivot, new Vector3(-0.08f, 0.32f, 0.13f), Quaternion.Euler(8f, 0f, 18f), new Vector3(0.10f, 0.22f, 0.03f), coatDark);
        MakePart("LapelR", PrimitiveType.Cube, torsoPivot, new Vector3(0.08f, 0.32f, 0.13f), Quaternion.Euler(8f, 0f, -18f), new Vector3(0.10f, 0.22f, 0.03f), coatDark);

        MakePart("ShoulderL", PrimitiveType.Cube, torsoPivot, new Vector3(-0.24f, 0.40f, 0f), Quaternion.Euler(0f, 0f, 12f), new Vector3(0.14f, 0.08f, 0.20f), coatDark);
        MakePart("ShoulderR", PrimitiveType.Cube, torsoPivot, new Vector3(0.24f, 0.40f, 0f), Quaternion.Euler(0f, 0f, -12f), new Vector3(0.14f, 0.08f, 0.20f), coatDark);

        MakePart("ChestStrap", PrimitiveType.Cube, torsoPivot, new Vector3(0.01f, 0.24f, 0.135f), Quaternion.Euler(0f, 0f, -32f), new Vector3(0.05f, 0.46f, 0.03f), strap);
        MakePart("StrapBuckle", PrimitiveType.Cube, torsoPivot, new Vector3(0.08f, 0.16f, 0.155f), Quaternion.Euler(0f, 0f, -32f), new Vector3(0.07f, 0.06f, 0.03f), metal);
        MakePart("StrapClasp", PrimitiveType.Cube, torsoPivot, new Vector3(0.08f, 0.16f, 0.172f), new Vector3(0.03f, 0.03f, 0.02f), metal);

        MakePart("Belt", PrimitiveType.Cube, torsoPivot, new Vector3(0f, -0.08f, 0.01f), new Vector3(0.48f, 0.07f, 0.30f), leather);
        MakePart("BeltBuckle", PrimitiveType.Cube, torsoPivot, new Vector3(0f, -0.08f, 0.165f), new Vector3(0.10f, 0.08f, 0.04f), metal);
        MakePart("BeltPin", PrimitiveType.Cube, torsoPivot, new Vector3(0f, -0.08f, 0.188f), new Vector3(0.02f, 0.05f, 0.02f), metal);

        MakePart("Neck", PrimitiveType.Cylinder, torsoPivot, new Vector3(0f, 0.56f, 0f), new Vector3(0.11f, 0.05f, 0.11f), skin);

        headPivot = NewEmpty("HeadPivot", torsoPivot).transform;
        headPivot.localPosition = new Vector3(0f, 0.70f, 0f);
        BuildHead(skin, hair, brow, eyeWhite, iris, pupil, highlight, mouth);

        leftArm = MakeLimb("LeftArm", torsoPivot, new Vector3(-0.30f, 0.40f, 0f), 0.58f, 0.11f, coat, coatDark, leather, gloves);
        rightArm = MakeLimb("RightArm", torsoPivot, new Vector3(0.30f, 0.40f, 0f), 0.58f, 0.11f, coat, coatDark, leather, gloves);

        coatTailL = MakeCoatTail("CoatTailL", torsoPivot, new Vector3(-0.14f, -0.16f, 0.02f), new Vector3(0.18f, 0.36f, 0.10f), coatDark);
        coatTailR = MakeCoatTail("CoatTailR", torsoPivot, new Vector3(0.14f, -0.16f, 0.02f), new Vector3(0.18f, 0.36f, 0.10f), coatDark);
        coatTailBack = MakeCoatTail("CoatTailBack", torsoPivot, new Vector3(0f, -0.16f, -0.12f), new Vector3(0.34f, 0.40f, 0.10f), coat);

        leftLeg = MakeLeg("LeftLeg", visualRoot, new Vector3(-0.12f, -0.28f, 0f), pants, boots, leather, sole);
        rightLeg = MakeLeg("RightLeg", visualRoot, new Vector3(0.12f, -0.28f, 0f), pants, boots, leather, sole);

        renderers = visualRoot.GetComponentsInChildren<Renderer>(true);
        built = true;
    }

    void BuildHead(Material skin, Material hair, Material brow, Material eyeWhite, Material iris, Material pupil, Material highlight, Material mouth)
    {
        MakePart("Head", PrimitiveType.Sphere, headPivot, Vector3.zero, new Vector3(0.32f, 0.34f, 0.32f), skin);
        MakePart("Jaw", PrimitiveType.Cube, headPivot, new Vector3(0f, -0.10f, 0.04f), new Vector3(0.22f, 0.10f, 0.20f), skin);
        MakePart("EarL", PrimitiveType.Sphere, headPivot, new Vector3(-0.16f, -0.01f, 0f), new Vector3(0.05f, 0.08f, 0.04f), skin);
        MakePart("EarR", PrimitiveType.Sphere, headPivot, new Vector3(0.16f, -0.01f, 0f), new Vector3(0.05f, 0.08f, 0.04f), skin);
        MakePart("Nose", PrimitiveType.Cube, headPivot, new Vector3(0f, -0.02f, 0.155f), new Vector3(0.04f, 0.05f, 0.04f), skin);
        MakePart("Mouth", PrimitiveType.Cube, headPivot, new Vector3(0f, -0.09f, 0.145f), new Vector3(0.08f, 0.016f, 0.02f), mouth);

        MakePart("HairCrown", PrimitiveType.Sphere, headPivot, new Vector3(0f, 0.10f, -0.02f), new Vector3(0.36f, 0.24f, 0.36f), hair);
        MakePart("HairVolume", PrimitiveType.Sphere, headPivot, new Vector3(0f, 0.16f, -0.03f), new Vector3(0.30f, 0.16f, 0.28f), hair);
        MakePart("Bangs", PrimitiveType.Cube, headPivot, new Vector3(-0.02f, 0.10f, 0.13f), Quaternion.Euler(18f, -8f, -12f), new Vector3(0.26f, 0.08f, 0.08f), hair);
        MakePart("BangsSide", PrimitiveType.Cube, headPivot, new Vector3(0.08f, 0.08f, 0.13f), Quaternion.Euler(16f, 10f, 14f), new Vector3(0.12f, 0.10f, 0.07f), hair);
        MakePart("HairSideL", PrimitiveType.Cube, headPivot, new Vector3(-0.16f, -0.02f, 0.02f), Quaternion.Euler(6f, 0f, 8f), new Vector3(0.06f, 0.22f, 0.12f), hair);
        MakePart("HairSideR", PrimitiveType.Cube, headPivot, new Vector3(0.16f, -0.02f, 0.02f), Quaternion.Euler(6f, 0f, -8f), new Vector3(0.06f, 0.22f, 0.12f), hair);
        MakePart("HairBack", PrimitiveType.Cube, headPivot, new Vector3(0f, -0.02f, -0.15f), new Vector3(0.30f, 0.28f, 0.12f), hair);
        MakePart("HairNape", PrimitiveType.Cube, headPivot, new Vector3(0f, -0.16f, -0.12f), new Vector3(0.22f, 0.12f, 0.10f), hair);

        MakePart("BrowL", PrimitiveType.Cube, headPivot, new Vector3(-0.07f, 0.08f, 0.145f), Quaternion.Euler(0f, 0f, 12f), new Vector3(0.08f, 0.016f, 0.02f), brow);
        MakePart("BrowR", PrimitiveType.Cube, headPivot, new Vector3(0.07f, 0.08f, 0.145f), Quaternion.Euler(0f, 0f, -12f), new Vector3(0.08f, 0.016f, 0.02f), brow);

        MakePart("EyeWhiteL", PrimitiveType.Sphere, headPivot, new Vector3(-0.07f, 0.03f, 0.145f), new Vector3(0.07f, 0.075f, 0.04f), eyeWhite);
        MakePart("EyeWhiteR", PrimitiveType.Sphere, headPivot, new Vector3(0.07f, 0.03f, 0.145f), new Vector3(0.07f, 0.075f, 0.04f), eyeWhite);
        MakePart("IrisL", PrimitiveType.Sphere, headPivot, new Vector3(-0.07f, 0.028f, 0.162f), new Vector3(0.042f, 0.046f, 0.028f), iris);
        MakePart("IrisR", PrimitiveType.Sphere, headPivot, new Vector3(0.07f, 0.028f, 0.162f), new Vector3(0.042f, 0.046f, 0.028f), iris);
        MakePart("PupilL", PrimitiveType.Sphere, headPivot, new Vector3(-0.07f, 0.028f, 0.172f), new Vector3(0.022f, 0.026f, 0.016f), pupil);
        MakePart("PupilR", PrimitiveType.Sphere, headPivot, new Vector3(0.07f, 0.028f, 0.172f), new Vector3(0.022f, 0.026f, 0.016f), pupil);
        MakePart("EyeHighlightL", PrimitiveType.Sphere, headPivot, new Vector3(-0.058f, 0.042f, 0.180f), new Vector3(0.014f, 0.014f, 0.010f), highlight);
        MakePart("EyeHighlightR", PrimitiveType.Sphere, headPivot, new Vector3(0.082f, 0.042f, 0.180f), new Vector3(0.014f, 0.014f, 0.010f), highlight);
    }

    Transform MakeLimb(string name, Transform parent, Vector3 shoulder, float length, float thickness, Material sleeve, Material cuff, Material bracer, Material glove)
    {
        Transform pivot = NewEmpty(name, parent).transform;
        pivot.localPosition = shoulder;
        MakePart(name + "Upper", PrimitiveType.Capsule, pivot, new Vector3(0f, -length * 0.28f, 0f), new Vector3(thickness, length * 0.28f, thickness), sleeve);
        MakePart(name + "Forearm", PrimitiveType.Capsule, pivot, new Vector3(0f, -length * 0.58f, 0f), new Vector3(thickness * 0.92f, length * 0.22f, thickness * 0.92f), sleeve);
        MakePart(name + "Cuff", PrimitiveType.Cylinder, pivot, new Vector3(0f, -length * 0.74f, 0f), new Vector3(thickness * 1.12f, 0.035f, thickness * 1.12f), cuff);
        MakePart(name + "Bracer", PrimitiveType.Cube, pivot, new Vector3(0f, -length * 0.68f, 0.01f), new Vector3(thickness * 1.18f, length * 0.16f, thickness * 1.18f), bracer);
        MakePart(name + "Hand", PrimitiveType.Cube, pivot, new Vector3(0f, -length * 0.88f, 0.01f), new Vector3(thickness * 1.05f, thickness * 1.15f, thickness * 0.85f), glove);
        MakePart(name + "Thumb", PrimitiveType.Cube, pivot, new Vector3(-thickness * 0.42f * Mathf.Sign(shoulder.x), -length * 0.84f, 0.04f), new Vector3(thickness * 0.38f, thickness * 0.55f, thickness * 0.38f), glove);
        return pivot;
    }

    Transform MakeLeg(string name, Transform parent, Vector3 hip, Material pants, Material boots, Material cuff, Material sole)
    {
        Transform pivot = NewEmpty(name, parent).transform;
        pivot.localPosition = hip;
        MakePart(name + "Thigh", PrimitiveType.Capsule, pivot, new Vector3(0f, -0.16f, 0f), new Vector3(0.13f, 0.16f, 0.13f), pants);
        MakePart(name + "Shin", PrimitiveType.Capsule, pivot, new Vector3(0f, -0.38f, 0f), new Vector3(0.115f, 0.14f, 0.115f), pants);
        MakePart(name + "BootShaft", PrimitiveType.Cube, pivot, new Vector3(0f, -0.50f, 0.01f), new Vector3(0.14f, 0.18f, 0.15f), boots);
        MakePart(name + "BootCuff", PrimitiveType.Cube, pivot, new Vector3(0f, -0.40f, 0.01f), new Vector3(0.155f, 0.05f, 0.165f), cuff);
        MakePart(name + "Boot", PrimitiveType.Cube, pivot, new Vector3(0f, -0.64f, 0.04f), new Vector3(0.145f, 0.12f, 0.24f), boots);
        MakePart(name + "Sole", PrimitiveType.Cube, pivot, new Vector3(0f, -0.71f, 0.04f), new Vector3(0.15f, 0.035f, 0.25f), sole);
        return pivot;
    }

    Transform MakeCoatTail(string name, Transform parent, Vector3 localPos, Vector3 flapScale, Material mat)
    {
        Transform pivot = NewEmpty(name, parent).transform;
        pivot.localPosition = localPos;
        MakePart(name + "Flap", PrimitiveType.Cube, pivot, new Vector3(0f, -flapScale.y * 0.5f, 0f), flapScale, mat);
        return pivot;
    }

    void Animate()
    {
        float planarSpeed = 0f;
        if (controller != null)
        {
            Vector3 v = controller.velocity;
            planarSpeed = new Vector3(v.x, 0f, v.z).magnitude;
        }

        bool walking = planarSpeed > 0.15f && !Inventory.IsOpen;
        if (walking)
            walkTime += Time.deltaTime * walkCycleSpeed * Mathf.Clamp(planarSpeed / 5f, 0.55f, 1.6f);
        else
            walkTime += Time.deltaTime * 1.6f;

        float swing;
        if (walking)
            swing = Mathf.Sin(walkTime) * walkSwing * Mathf.Clamp01(planarSpeed / 4.5f);
        else
            swing = Mathf.Sin(walkTime) * idleSway;

        float breath = Mathf.Sin(Time.time * idleBreath);
        float armIdle = walking ? 0f : breath * 1.6f;
        float follow = 1f - Mathf.Exp(-12f * Time.deltaTime);

        if (leftArm != null)
            leftArm.localRotation = Quaternion.Slerp(leftArm.localRotation, Quaternion.Euler(swing + armIdle, 0f, 8f), follow);
        if (rightArm != null)
            rightArm.localRotation = Quaternion.Slerp(rightArm.localRotation, Quaternion.Euler(-swing - armIdle, 0f, -8f), follow);
        if (leftLeg != null)
            leftLeg.localRotation = Quaternion.Slerp(leftLeg.localRotation, Quaternion.Euler(-swing * 0.85f, 0f, 0f), follow);
        if (rightLeg != null)
            rightLeg.localRotation = Quaternion.Slerp(rightLeg.localRotation, Quaternion.Euler(swing * 0.85f, 0f, 0f), follow);

        float tailAmp = walking ? coatSway * Mathf.Clamp01(planarSpeed / 4.5f) : 2.4f;
        float tailSwing = Mathf.Sin(walkTime) * tailAmp;
        if (coatTailL != null)
            coatTailL.localRotation = Quaternion.Slerp(coatTailL.localRotation, Quaternion.Euler(tailSwing * 0.7f, 0f, 7f + tailSwing * 0.2f), follow);
        if (coatTailR != null)
            coatTailR.localRotation = Quaternion.Slerp(coatTailR.localRotation, Quaternion.Euler(-tailSwing * 0.7f, 0f, -7f - tailSwing * 0.2f), follow);
        if (coatTailBack != null)
            coatTailBack.localRotation = Quaternion.Slerp(coatTailBack.localRotation, Quaternion.Euler(6f + Mathf.Abs(tailSwing) * 0.35f, tailSwing * 0.25f, tailSwing * 0.3f), follow);

        if (torsoPivot != null)
        {
            float breathScale = walking ? 0.006f : 0.014f;
            torsoPivot.localPosition = new Vector3(0f, breath * (walking ? 0.004f : 0.01f), 0f);
            torsoPivot.localScale = new Vector3(1f + breath * breathScale * 0.55f, 1f + breath * breathScale, 1f + breath * breathScale * 0.7f);
            float torsoTwist = walking ? Mathf.Sin(walkTime) * 3.2f : breath * 0.8f;
            torsoPivot.localRotation = Quaternion.Slerp(torsoPivot.localRotation, Quaternion.Euler(walking ? 2.2f : breath * 0.6f, torsoTwist, 0f), follow);
        }

        float pitch = movement != null ? movement.LookPitch : 0f;
        if (headPivot != null)
        {
            Quaternion target = Quaternion.Euler(pitch, 0f, 0f);
            headPivot.localRotation = Quaternion.Slerp(headPivot.localRotation, target, 1f - Mathf.Exp(-14f * Time.deltaTime));
        }
    }

    void ApplyVisibility()
    {
        bool hide = playerCamera == null || playerCamera.IsFirstPerson;
        if (renderers == null) return;

        for (int i = 0; i < renderers.Length; i++)
        {
            if (renderers[i] != null)
                renderers[i].enabled = !hide;
        }
    }

    GameObject NewEmpty(string name, Transform parent)
    {
        GameObject go = new GameObject(name);
        go.layer = 2;
        go.transform.SetParent(parent, false);
        go.transform.localPosition = Vector3.zero;
        go.transform.localRotation = Quaternion.identity;
        go.transform.localScale = Vector3.one;
        return go;
    }

    GameObject MakePart(string name, PrimitiveType type, Transform parent, Vector3 localPos, Vector3 localScale, Material mat)
    {
        return MakePart(name, type, parent, localPos, Quaternion.identity, localScale, mat);
    }

    GameObject MakePart(string name, PrimitiveType type, Transform parent, Vector3 localPos, Quaternion localRot, Vector3 localScale, Material mat)
    {
        GameObject go = GameObject.CreatePrimitive(type);
        go.name = name;
        go.layer = 2;
        go.transform.SetParent(parent, false);
        go.transform.localPosition = localPos;
        go.transform.localRotation = localRot;
        go.transform.localScale = localScale;

        Collider col = go.GetComponent<Collider>();
        if (col != null)
        {
            col.enabled = false;
            Destroy(col);
        }

        Renderer renderer = go.GetComponent<Renderer>();
        if (renderer != null)
        {
            renderer.sharedMaterial = mat;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
        }

        return go;
    }

    Material MakeMat(Color color, float smoothness)
    {
        return MakeMat(color, smoothness, 0f);
    }

    Material MakeMat(Color color, float smoothness, float metallic)
    {
        Shader shader = Shader.Find("Universal Render Pipeline/Lit");
        if (shader == null)
            shader = Shader.Find("Universal Render Pipeline/Simple Lit");
        if (shader == null)
            shader = Shader.Find("Standard");
        if (shader == null)
            shader = Shader.Find("Diffuse");

        Material mat = new Material(shader != null ? shader : Shader.Find("Sprites/Default"));
        if (mat.HasProperty("_BaseColor"))
            mat.SetColor("_BaseColor", color);
        if (mat.HasProperty("_Color"))
            mat.SetColor("_Color", color);
        mat.color = color;

        if (mat.HasProperty("_Smoothness"))
            mat.SetFloat("_Smoothness", smoothness);
        if (mat.HasProperty("_Metallic"))
            mat.SetFloat("_Metallic", metallic);
        if (mat.HasProperty("_Glossiness"))
            mat.SetFloat("_Glossiness", smoothness);

        return mat;
    }
}
