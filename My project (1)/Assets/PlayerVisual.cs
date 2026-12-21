using UnityEngine;

[DefaultExecutionOrder(20)]
public class PlayerVisual : MonoBehaviour
{
    public float walkSwing = 28f;
    public float walkCycleSpeed = 9f;
    public float idleSway = 2.2f;

    Transform visualRoot;
    Transform headPivot;
    Transform leftArm;
    Transform rightArm;
    Transform leftLeg;
    Transform rightLeg;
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

        Material coat = MakeMat(new Color(0.07f, 0.07f, 0.09f, 1f), 0.18f);
        Material coatDark = MakeMat(new Color(0.04f, 0.04f, 0.05f, 1f), 0.12f);
        Material pants = MakeMat(new Color(0.09f, 0.09f, 0.11f, 1f), 0.16f);
        Material boots = MakeMat(new Color(0.05f, 0.05f, 0.06f, 1f), 0.22f);
        Material skin = MakeMat(new Color(0.86f, 0.71f, 0.60f, 1f), 0.28f);
        Material hair = MakeMat(new Color(0.05f, 0.05f, 0.06f, 1f), 0.2f);
        Material eyeWhite = MakeMat(new Color(0.93f, 0.93f, 0.94f, 1f), 0.45f);
        Material eyeDark = MakeMat(new Color(0.12f, 0.14f, 0.18f, 1f), 0.55f);
        Material collar = MakeMat(new Color(0.16f, 0.16f, 0.18f, 1f), 0.2f);

        // Темне пальто в силуеті SAO: торс, поділ і комір.
        MakePart("Coat", PrimitiveType.Cube, visualRoot, new Vector3(0f, 0.18f, 0f), new Vector3(0.46f, 0.62f, 0.26f), coat);
        MakePart("CoatSkirt", PrimitiveType.Cube, visualRoot, new Vector3(0f, -0.22f, 0.01f), new Vector3(0.52f, 0.42f, 0.30f), coatDark);
        MakePart("Collar", PrimitiveType.Cube, visualRoot, new Vector3(0f, 0.50f, 0.02f), new Vector3(0.28f, 0.08f, 0.22f), collar);
        MakePart("Neck", PrimitiveType.Cylinder, visualRoot, new Vector3(0f, 0.56f, 0f), new Vector3(0.12f, 0.05f, 0.12f), skin);

        headPivot = NewEmpty("HeadPivot", visualRoot).transform;
        headPivot.localPosition = new Vector3(0f, 0.70f, 0f);
        MakePart("Head", PrimitiveType.Sphere, headPivot, Vector3.zero, new Vector3(0.34f, 0.36f, 0.34f), skin);
        MakePart("Hair", PrimitiveType.Sphere, headPivot, new Vector3(0f, 0.08f, -0.02f), new Vector3(0.38f, 0.30f, 0.38f), hair);
        MakePart("HairBack", PrimitiveType.Cube, headPivot, new Vector3(0f, -0.02f, -0.14f), new Vector3(0.30f, 0.28f, 0.12f), hair);
        MakePart("Bangs", PrimitiveType.Cube, headPivot, new Vector3(0f, 0.10f, 0.12f), new Vector3(0.30f, 0.10f, 0.10f), hair);

        MakePart("EyeWhiteL", PrimitiveType.Sphere, headPivot, new Vector3(-0.07f, 0.03f, 0.145f), new Vector3(0.07f, 0.08f, 0.04f), eyeWhite);
        MakePart("EyeWhiteR", PrimitiveType.Sphere, headPivot, new Vector3(0.07f, 0.03f, 0.145f), new Vector3(0.07f, 0.08f, 0.04f), eyeWhite);
        MakePart("EyeL", PrimitiveType.Sphere, headPivot, new Vector3(-0.07f, 0.03f, 0.162f), new Vector3(0.04f, 0.05f, 0.03f), eyeDark);
        MakePart("EyeR", PrimitiveType.Sphere, headPivot, new Vector3(0.07f, 0.03f, 0.162f), new Vector3(0.04f, 0.05f, 0.03f), eyeDark);

        leftArm = MakeLimb("LeftArm", visualRoot, new Vector3(-0.30f, 0.42f, 0f), 0.58f, 0.11f, coat, skin);
        rightArm = MakeLimb("RightArm", visualRoot, new Vector3(0.30f, 0.42f, 0f), 0.58f, 0.11f, coat, skin);
        leftLeg = MakeLeg("LeftLeg", visualRoot, new Vector3(-0.12f, -0.28f, 0f), pants, boots);
        rightLeg = MakeLeg("RightLeg", visualRoot, new Vector3(0.12f, -0.28f, 0f), pants, boots);

        renderers = visualRoot.GetComponentsInChildren<Renderer>(true);
        built = true;
    }

    Transform MakeLimb(string name, Transform parent, Vector3 shoulder, float length, float thickness, Material sleeve, Material skin)
    {
        Transform pivot = NewEmpty(name, parent).transform;
        pivot.localPosition = shoulder;
        MakePart(name + "Upper", PrimitiveType.Capsule, pivot, new Vector3(0f, -length * 0.38f, 0f), new Vector3(thickness, length * 0.38f, thickness), sleeve);
        MakePart(name + "Hand", PrimitiveType.Sphere, pivot, new Vector3(0f, -length * 0.82f, 0f), new Vector3(thickness * 1.15f, thickness * 1.15f, thickness * 1.15f), skin);
        return pivot;
    }

    Transform MakeLeg(string name, Transform parent, Vector3 hip, Material pants, Material boots)
    {
        Transform pivot = NewEmpty(name, parent).transform;
        pivot.localPosition = hip;
        MakePart(name + "Upper", PrimitiveType.Capsule, pivot, new Vector3(0f, -0.28f, 0f), new Vector3(0.13f, 0.28f, 0.13f), pants);
        MakePart(name + "Boot", PrimitiveType.Cube, pivot, new Vector3(0f, -0.64f, 0.03f), new Vector3(0.14f, 0.16f, 0.22f), boots);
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

        if (leftArm != null)
            leftArm.localRotation = Quaternion.Slerp(leftArm.localRotation, Quaternion.Euler(swing, 0f, 8f), 1f - Mathf.Exp(-12f * Time.deltaTime));
        if (rightArm != null)
            rightArm.localRotation = Quaternion.Slerp(rightArm.localRotation, Quaternion.Euler(-swing, 0f, -8f), 1f - Mathf.Exp(-12f * Time.deltaTime));
        if (leftLeg != null)
            leftLeg.localRotation = Quaternion.Slerp(leftLeg.localRotation, Quaternion.Euler(-swing * 0.85f, 0f, 0f), 1f - Mathf.Exp(-12f * Time.deltaTime));
        if (rightLeg != null)
            rightLeg.localRotation = Quaternion.Slerp(rightLeg.localRotation, Quaternion.Euler(swing * 0.85f, 0f, 0f), 1f - Mathf.Exp(-12f * Time.deltaTime));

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
        GameObject go = GameObject.CreatePrimitive(type);
        go.name = name;
        go.layer = 2;
        go.transform.SetParent(parent, false);
        go.transform.localPosition = localPos;
        go.transform.localRotation = Quaternion.identity;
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
            mat.SetFloat("_Metallic", 0f);
        if (mat.HasProperty("_Glossiness"))
            mat.SetFloat("_Glossiness", smoothness);

        return mat;
    }
}
