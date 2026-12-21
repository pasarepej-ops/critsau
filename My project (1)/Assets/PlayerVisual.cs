using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

[DefaultExecutionOrder(20)]
public class PlayerVisual : MonoBehaviour
{
    public float walkSwing = 28f;
    public float walkCycleSpeed = 9f;
    public float idleSway = 2.2f;
    public float idleBreath = 1.55f;
    public float coatSway = 10f;

    const float Px = 0.05f;
    const float TexSize = 128f;
    const int PreviewLayerIgnore = 2;

    Transform visualRoot;
    Transform motionRoot;
    Transform headPivot;
    Transform leftArm;
    Transform rightArm;
    Transform leftLeg;
    Transform rightLeg;
    Transform coatTailPivot;
    Renderer[] renderers;
    CharacterController controller;
    PlayerMovement movement;
    PlayerCamera playerCamera;
    readonly List<Mesh> ownedMeshes = new List<Mesh>();
    readonly List<Material> ownedMaterials = new List<Material>();
    Texture2D skinTexture;
    Material bodyMaterial;
    Material overlayMaterial;
    float walkTime;
    float breathTime;
    bool built;
    bool forcedHidden;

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

    void OnDestroy()
    {
        for (int i = 0; i < ownedMeshes.Count; i++)
        {
            if (ownedMeshes[i] != null)
                Destroy(ownedMeshes[i]);
        }
        ownedMeshes.Clear();

        for (int i = 0; i < ownedMaterials.Count; i++)
        {
            if (ownedMaterials[i] != null)
                Destroy(ownedMaterials[i]);
        }
        ownedMaterials.Clear();

        if (skinTexture != null && skinTexture.name == "PlayerSkin128Fallback")
            Destroy(skinTexture);
    }

    public void SetVisible(bool visible)
    {
        forcedHidden = !visible;
        if (!built) return;
        ApplyVisibility();
    }

    void Build()
    {
        if (built) return;

        Transform existing = transform.Find("CharacterVisual");
        if (existing != null)
            Destroy(existing.gameObject);

        LoadSkin();
        bodyMaterial = MakeSkinMaterial(false);
        overlayMaterial = MakeSkinMaterial(true);

        visualRoot = NewEmpty("CharacterVisual", transform).transform;
        motionRoot = NewEmpty("MotionRoot", visualRoot).transform;

        float head = 10f * Px;
        float torsoH = 14f * Px;
        float torsoW = 10f * Px;
        float torsoD = 6f * Px;
        float coatW = 12f * Px;
        float coatH = 14f * Px;
        float coatD = 8f * Px;
        float armW = 4f * Px;
        float armH = 14f * Px;
        float armD = 4f * Px;
        float legW = 5f * Px;
        float legH = 14f * Px;
        float legD = 5f * Px;

        float feetY = -0.98f;
        float hipY = feetY + legH;
        float neckY = hipY + torsoH;
        float torsoCenterY = hipY + torsoH * 0.5f;

        visualRoot.localPosition = new Vector3(0f, -0.04f, 0f);

        MakeBoxPart("Torso", motionRoot, new Vector3(0f, torsoCenterY, 0f),
            new Vector3(torsoW, torsoH, torsoD), 2, 26, 10, 14, 6, bodyMaterial, 1f);

        MakeBoxPart("CoatUpper", motionRoot, new Vector3(0f, torsoCenterY, 0f),
            new Vector3(coatW + 0.012f, coatH + 0.008f, coatD + 0.012f), 40, 26, 12, 14, 8, overlayMaterial, 1f);

        MakeBoxPart("CoatCollar", motionRoot, new Vector3(0f, neckY + 0.035f, -0.01f),
            new Vector3(coatW * 0.92f, 0.09f, coatD * 0.92f), 40, 26, 12, 14, 8, overlayMaterial, 1f);

        coatTailPivot = NewEmpty("CoatTailPivot", motionRoot).transform;
        coatTailPivot.localPosition = new Vector3(0f, hipY + 0.01f, 0f);
        // Slightly shorter than the legs so the boots and ragged hem stay readable.
        float tailH = coatH * 0.86f;
        MakeBoxPart("CoatTails", coatTailPivot, new Vector3(0f, -tailH * 0.5f, 0.004f),
            new Vector3(coatW + 0.02f, tailH, coatD + 0.03f), 84, 26, 12, 14, 8, overlayMaterial, 1.16f);

        headPivot = NewEmpty("HeadPivot", motionRoot).transform;
        headPivot.localPosition = new Vector3(0f, neckY, 0f);
        MakeBoxPart("Head", headPivot, new Vector3(0f, head * 0.5f, 0f),
            new Vector3(head, head, head), 2, 2, 10, 10, 10, bodyMaterial, 1f);

        float hair = head * 1.08f;
        MakeBoxPart("HairOverlay", headPivot, new Vector3(0f, head * 0.5f + 0.006f, -0.004f),
            new Vector3(hair, hair, hair), 46, 2, 10, 10, 10, overlayMaterial, 1f);
        BuildHairSpikes(headPivot, head);

        float shoulderX = torsoW * 0.5f + armW * 0.5f + 0.01f;
        float shoulderY = neckY - 0.02f;
        rightArm = MakeLimb("RightArm", motionRoot, new Vector3(shoulderX, shoulderY, 0f),
            new Vector3(armW, armH, armD), 2, 54, 4, 14, 4);
        leftArm = MakeLimb("LeftArm", motionRoot, new Vector3(-shoulderX, shoulderY, 0f),
            new Vector3(armW, armH, armD), 24, 54, 4, 14, 4);

        float hipX = 0.125f;
        rightLeg = MakeLimb("RightLeg", motionRoot, new Vector3(hipX, hipY, 0f),
            new Vector3(legW, legH, legD), 48, 54, 5, 14, 5);
        leftLeg = MakeLimb("LeftLeg", motionRoot, new Vector3(-hipX, hipY, 0f),
            new Vector3(legW, legH, legD), 74, 54, 5, 14, 5);

        Transform katana = NewEmpty("Katana", motionRoot).transform;
        katana.localPosition = new Vector3(0.07f, neckY - 0.16f, -(coatD * 0.5f + 0.03f));
        katana.localRotation = Quaternion.Euler(8f, 18f, 38f);
        MakeBoxPart("KatanaMesh", katana, Vector3.zero,
            new Vector3(3f * Px, 24f * Px, 2f * Px), 2, 82, 3, 24, 2, bodyMaterial, 1f);

        renderers = visualRoot.GetComponentsInChildren<Renderer>(true);
        built = true;
    }

    void BuildHairSpikes(Transform parent, float head)
    {
        // Extra voxel spikes use the hair island so the swept-back silhouette reads in 3D.
        MakeSpike("HairSpikeTop", parent, new Vector3(0f, head + 0.07f, -0.04f), new Vector3(0.16f, 0.14f, 0.18f));
        MakeSpike("HairSpikeBack", parent, new Vector3(0f, head * 0.72f, -head * 0.62f), new Vector3(0.22f, 0.18f, 0.16f));
        MakeSpike("HairSpikeL", parent, new Vector3(-0.16f, head * 0.92f, -0.10f), new Vector3(0.10f, 0.16f, 0.14f));
        MakeSpike("HairSpikeR", parent, new Vector3(0.16f, head * 0.92f, -0.10f), new Vector3(0.10f, 0.16f, 0.14f));
        MakeSpike("HairSpikeCrest", parent, new Vector3(0.02f, head + 0.02f, -0.16f), new Vector3(0.12f, 0.12f, 0.20f));
    }

    void MakeSpike(string name, Transform parent, Vector3 localPos, Vector3 size)
    {
        Mesh mesh = BuildSolidUvMesh(name + "Mesh", size, 56, 2, 10, 10);
        ownedMeshes.Add(mesh);

        GameObject go = NewEmpty(name, parent);
        go.transform.localPosition = localPos;
        MeshFilter filter = go.AddComponent<MeshFilter>();
        filter.sharedMesh = mesh;
        MeshRenderer renderer = go.AddComponent<MeshRenderer>();
        renderer.sharedMaterial = overlayMaterial;
        renderer.shadowCastingMode = ShadowCastingMode.On;
        renderer.receiveShadows = true;
    }

    Transform MakeLimb(string name, Transform parent, Vector3 pivot, Vector3 size, int ox, int oy, int bw, int bh, int bd)
    {
        Transform t = NewEmpty(name, parent).transform;
        t.localPosition = pivot;
        MakeBoxPart(name + "Mesh", t, new Vector3(0f, -size.y * 0.5f, 0f), size, ox, oy, bw, bh, bd, bodyMaterial, 1f);
        return t;
    }

    void MakeBoxPart(string name, Transform parent, Vector3 localPos, Vector3 size,
        int ox, int oy, int bw, int bh, int bd, Material mat, float flareBottom)
    {
        Mesh mesh = BuildBoxMesh(name + "Mesh", size, ox, oy, bw, bh, bd, flareBottom);
        ownedMeshes.Add(mesh);

        GameObject go = NewEmpty(name, parent);
        go.transform.localPosition = localPos;
        MeshFilter filter = go.AddComponent<MeshFilter>();
        filter.sharedMesh = mesh;
        MeshRenderer renderer = go.AddComponent<MeshRenderer>();
        renderer.sharedMaterial = mat;
        renderer.shadowCastingMode = ShadowCastingMode.On;
        renderer.receiveShadows = true;
    }

    Mesh BuildBoxMesh(string name, Vector3 size, int ox, int oy, int bw, int bh, int bd, float flareBottom)
    {
        MeshBuf buf = new MeshBuf();
        AddMinecraftBox(buf, Vector3.zero, size, ox, oy, bw, bh, bd, flareBottom);

        Mesh mesh = new Mesh();
        mesh.name = name;
        mesh.SetVertices(buf.vertices);
        mesh.SetNormals(buf.normals);
        mesh.SetUVs(0, buf.uvs);
        mesh.SetTriangles(buf.triangles, 0);
        mesh.RecalculateBounds();
        return mesh;
    }

    Mesh BuildSolidUvMesh(string name, Vector3 size, int x, int y, int w, int h)
    {
        MeshBuf buf = new MeshBuf();
        AddSolidUvBox(buf, Vector3.zero, size, x, y, w, h);

        Mesh mesh = new Mesh();
        mesh.name = name;
        mesh.SetVertices(buf.vertices);
        mesh.SetNormals(buf.normals);
        mesh.SetUVs(0, buf.uvs);
        mesh.SetTriangles(buf.triangles, 0);
        mesh.RecalculateBounds();
        return mesh;
    }

    // Blockbench / Minecraft box unwrap. Image Y grows downward, Unity V grows upward.
    static void AddMinecraftBox(MeshBuf buf, Vector3 center, Vector3 size,
        int ox, int oy, int bw, int bh, int bd, float flareBottom)
    {
        float hx = size.x * 0.5f;
        float hy = size.y * 0.5f;
        float hz = size.z * 0.5f;
        float fx = hx * flareBottom;
        float fz = hz * flareBottom;

        Vector3 nnn = center + new Vector3(-hx, hy, -hz);
        Vector3 pnn = center + new Vector3(hx, hy, -hz);
        Vector3 npn = center + new Vector3(-hx, hy, hz);
        Vector3 ppn = center + new Vector3(hx, hy, hz);
        Vector3 nnp = center + new Vector3(-fx, -hy, -fz);
        Vector3 pnp = center + new Vector3(fx, -hy, -fz);
        Vector3 npp = center + new Vector3(-fx, -hy, fz);
        Vector3 ppp = center + new Vector3(fx, -hy, fz);

        // Top (ox+bd, oy, bw, bd)
        AddFace(buf, npn, ppn, pnn, nnn, Vector3.up, Uv(ox + bd, oy, bw, bd, FaceUv.Top), false);
        // Bottom (ox+bd+bw, oy, bw, bd)
        AddFace(buf, nnp, pnp, ppp, npp, Vector3.down, Uv(ox + bd + bw, oy, bw, bd, FaceUv.Bottom), false);
        // Right +X (ox, oy+bd, bd, bh)
        AddFace(buf, ppp, ppn, pnn, pnp, Vector3.right, Uv(ox, oy + bd, bd, bh, FaceUv.Right), true);
        // Front +Z (ox+bd, oy+bd, bw, bh)
        AddFace(buf, npp, npn, ppn, ppp, Vector3.forward, Uv(ox + bd, oy + bd, bw, bh, FaceUv.Front), true);
        // Left -X (ox+bd+bw, oy+bd, bd, bh)
        AddFace(buf, nnp, nnn, npn, npp, Vector3.left, Uv(ox + bd + bw, oy + bd, bd, bh, FaceUv.Left), true);
        // Back -Z (ox+bd+bw+bd, oy+bd, bw, bh)
        AddFace(buf, pnp, pnn, nnn, nnp, Vector3.back, Uv(ox + bd + bw + bd, oy + bd, bw, bh, FaceUv.Back), true);
    }

    static void AddSolidUvBox(MeshBuf buf, Vector3 center, Vector3 size, int x, int y, int w, int h)
    {
        float hx = size.x * 0.5f;
        float hy = size.y * 0.5f;
        float hz = size.z * 0.5f;

        Vector3 nnn = center + new Vector3(-hx, hy, -hz);
        Vector3 pnn = center + new Vector3(hx, hy, -hz);
        Vector3 npn = center + new Vector3(-hx, hy, hz);
        Vector3 ppn = center + new Vector3(hx, hy, hz);
        Vector3 nnp = center + new Vector3(-hx, -hy, -hz);
        Vector3 pnp = center + new Vector3(hx, -hy, -hz);
        Vector3 npp = center + new Vector3(-hx, -hy, hz);
        Vector3 ppp = center + new Vector3(hx, -hy, hz);

        Vector2[] uv = Uv(x, y, w, h, FaceUv.Front);
        AddFace(buf, npn, ppn, pnn, nnn, Vector3.up, uv, false);
        AddFace(buf, nnp, pnp, ppp, npp, Vector3.down, uv, false);
        AddFace(buf, ppp, ppn, pnn, pnp, Vector3.right, uv, true);
        AddFace(buf, npp, npn, ppn, ppp, Vector3.forward, uv, true);
        AddFace(buf, nnp, nnn, npn, npp, Vector3.left, uv, true);
        AddFace(buf, pnp, pnn, nnn, nnp, Vector3.back, uv, true);
    }

    enum FaceUv { Top, Bottom, Right, Front, Left, Back }

    static Vector2[] Uv(int x, int y, int w, int h, FaceUv face)
    {
        float u0 = x / TexSize;
        float u1 = (x + w) / TexSize;
        float vTop = 1f - y / TexSize;
        float vBot = 1f - (y + h) / TexSize;

        // Corner order matches AddFace: 0 bottom-left, 1 top-left, 2 top-right, 3 bottom-right
        // as seen from outside with the face's local "right" axis.
        switch (face)
        {
            case FaceUv.Top:
                return new[] {
                    new Vector2(u0, vBot), new Vector2(u0, vTop), new Vector2(u1, vTop), new Vector2(u1, vBot)
                };
            case FaceUv.Bottom:
                return new[] {
                    new Vector2(u0, vTop), new Vector2(u0, vBot), new Vector2(u1, vBot), new Vector2(u1, vTop)
                };
            case FaceUv.Right:
                return new[] {
                    new Vector2(u1, vBot), new Vector2(u1, vTop), new Vector2(u0, vTop), new Vector2(u0, vBot)
                };
            case FaceUv.Front:
                // Unity +Z front view looks toward -Z, so screen-left is +X.
                // Map the PNG as drawn when the player faces the camera.
                return new[] {
                    new Vector2(u1, vBot), new Vector2(u1, vTop), new Vector2(u0, vTop), new Vector2(u0, vBot)
                };
            case FaceUv.Left:
                return new[] {
                    new Vector2(u0, vBot), new Vector2(u0, vTop), new Vector2(u1, vTop), new Vector2(u1, vBot)
                };
            default:
                return new[] {
                    new Vector2(u0, vBot), new Vector2(u0, vTop), new Vector2(u1, vTop), new Vector2(u1, vBot)
                };
        }
    }

    static void AddFace(MeshBuf buf, Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, Vector2[] uv, bool flipWinding)
    {
        int i = buf.vertices.Count;
        buf.vertices.Add(a);
        buf.vertices.Add(b);
        buf.vertices.Add(c);
        buf.vertices.Add(d);
        buf.normals.Add(normal);
        buf.normals.Add(normal);
        buf.normals.Add(normal);
        buf.normals.Add(normal);
        buf.uvs.Add(uv[0]);
        buf.uvs.Add(uv[1]);
        buf.uvs.Add(uv[2]);
        buf.uvs.Add(uv[3]);

        if (flipWinding)
        {
            buf.triangles.Add(i);
            buf.triangles.Add(i + 2);
            buf.triangles.Add(i + 1);
            buf.triangles.Add(i);
            buf.triangles.Add(i + 3);
            buf.triangles.Add(i + 2);
        }
        else
        {
            buf.triangles.Add(i);
            buf.triangles.Add(i + 1);
            buf.triangles.Add(i + 2);
            buf.triangles.Add(i);
            buf.triangles.Add(i + 2);
            buf.triangles.Add(i + 3);
        }
    }

    void LoadSkin()
    {
        skinTexture = Resources.Load<Texture2D>("Textures/PlayerSkin128");
        if (skinTexture == null)
        {
            skinTexture = new Texture2D(128, 128, TextureFormat.RGBA32, false);
            skinTexture.name = "PlayerSkin128Fallback";
            Color[] fill = new Color[128 * 128];
            for (int i = 0; i < fill.Length; i++)
                fill[i] = new Color(0.12f, 0.12f, 0.14f, 1f);
            skinTexture.SetPixels(fill);
            skinTexture.Apply(false, false);
        }

        skinTexture.filterMode = FilterMode.Point;
        skinTexture.wrapMode = TextureWrapMode.Clamp;
        skinTexture.anisoLevel = 0;
    }

    Material MakeSkinMaterial(bool overlay)
    {
        Shader shader = Shader.Find("Universal Render Pipeline/Lit");
        if (shader == null)
            shader = Shader.Find("Universal Render Pipeline/Simple Lit");
        if (shader == null)
            shader = Shader.Find("Standard");
        if (shader == null)
            shader = Shader.Find("Diffuse");

        Material mat = new Material(shader != null ? shader : Shader.Find("Sprites/Default"));
        mat.name = overlay ? "PlayerSkinOverlay" : "PlayerSkinBody";
        ownedMaterials.Add(mat);

        if (mat.HasProperty("_BaseMap"))
            mat.SetTexture("_BaseMap", skinTexture);
        if (mat.HasProperty("_MainTex"))
            mat.SetTexture("_MainTex", skinTexture);
        if (mat.HasProperty("_BaseColor"))
            mat.SetColor("_BaseColor", Color.white);
        if (mat.HasProperty("_Color"))
            mat.SetColor("_Color", Color.white);
        mat.color = Color.white;

        if (mat.HasProperty("_Smoothness"))
            mat.SetFloat("_Smoothness", 0.04f);
        if (mat.HasProperty("_Metallic"))
            mat.SetFloat("_Metallic", 0f);
        if (mat.HasProperty("_Glossiness"))
            mat.SetFloat("_Glossiness", 0.04f);
        if (mat.HasProperty("_SpecColor"))
            mat.SetColor("_SpecColor", Color.black);

        // Alpha clipping keeps hair bangs, coat slit, and ragged tails crisp.
        if (mat.HasProperty("_AlphaClip"))
            mat.SetFloat("_AlphaClip", 1f);
        if (mat.HasProperty("_Cutoff"))
            mat.SetFloat("_Cutoff", 0.5f);
        if (mat.HasProperty("_Mode"))
            mat.SetFloat("_Mode", 1f);
        if (mat.HasProperty("_Surface"))
            mat.SetFloat("_Surface", 0f);
        if (mat.HasProperty("_AlphaToMask"))
            mat.SetFloat("_AlphaToMask", 1f);
        mat.EnableKeyword("_ALPHATEST_ON");
        mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
        mat.SetOverrideTag("RenderType", "TransparentCutout");
        mat.renderQueue = (int)RenderQueue.AlphaTest;

        if (mat.HasProperty("_Cull"))
            mat.SetFloat("_Cull", overlay ? 0f : 2f);
        mat.doubleSidedGI = overlay;
        if (overlay)
            mat.EnableKeyword("_DOUBLESIDED_ON");

        return mat;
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

        breathTime += Time.deltaTime * idleBreath;

        float swing;
        if (walking)
            swing = Mathf.Sin(walkTime) * walkSwing * Mathf.Clamp01(planarSpeed / 4.5f);
        else
            swing = Mathf.Sin(walkTime) * idleSway;

        float damp = 1f - Mathf.Exp(-12f * Time.deltaTime);
        if (leftArm != null)
            leftArm.localRotation = Quaternion.Slerp(leftArm.localRotation, Quaternion.Euler(swing, 0f, 8f), damp);
        if (rightArm != null)
            rightArm.localRotation = Quaternion.Slerp(rightArm.localRotation, Quaternion.Euler(-swing, 0f, -8f), damp);
        if (leftLeg != null)
            leftLeg.localRotation = Quaternion.Slerp(leftLeg.localRotation, Quaternion.Euler(-swing * 0.85f, 0f, 0f), damp);
        if (rightLeg != null)
            rightLeg.localRotation = Quaternion.Slerp(rightLeg.localRotation, Quaternion.Euler(swing * 0.85f, 0f, 0f), damp);

        if (coatTailPivot != null)
        {
            float sway = walking
                ? Mathf.Sin(walkTime) * coatSway * Mathf.Clamp01(planarSpeed / 4.5f)
                : Mathf.Sin(breathTime * 0.85f) * 2.4f;
            float lift = walking ? Mathf.Abs(Mathf.Sin(walkTime)) * 3.5f : Mathf.Sin(breathTime) * 0.8f;
            Quaternion tailTarget = Quaternion.Euler(lift + Mathf.Abs(sway) * 0.15f, 0f, sway * 0.35f);
            coatTailPivot.localRotation = Quaternion.Slerp(coatTailPivot.localRotation, tailTarget, damp);
        }

        if (motionRoot != null)
        {
            float breath = Mathf.Sin(breathTime) * (walking ? 0.004f : 0.008f);
            motionRoot.localPosition = new Vector3(0f, breath, 0f);
            float squash = 1f + Mathf.Sin(breathTime) * 0.008f;
            motionRoot.localScale = new Vector3(1f, squash, 1f);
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
        bool hide = forcedHidden || playerCamera == null || playerCamera.IsFirstPerson;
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
        go.layer = PreviewLayerIgnore;
        go.transform.SetParent(parent, false);
        go.transform.localPosition = Vector3.zero;
        go.transform.localRotation = Quaternion.identity;
        go.transform.localScale = Vector3.one;
        return go;
    }

    class MeshBuf
    {
        public readonly List<Vector3> vertices = new List<Vector3>(24);
        public readonly List<Vector3> normals = new List<Vector3>(24);
        public readonly List<Vector2> uvs = new List<Vector2>(24);
        public readonly List<int> triangles = new List<int>(36);
    }
}
