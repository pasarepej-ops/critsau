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

    const int PreviewLayerIgnore = 2;

    // Visual-hull meshes are already fitted so local height is 2.30.
    // Under the player's 0.8 scale that is 1.84 world blocks, boots on y = 0.
    const float FitScale = 1.0f;
    const float HipY = 0.0f;
    const float WaistY = 0.0f;
    const float ShoulderY = 0.627273f;
    const float NeckY = 0.731818f;
    const float LeftShoulderX = 0.278476f;
    const float RightShoulderX = 0.244251f;
    const float LeftHipX = 0.173930f;
    const float RightHipX = 0.191979f;
    const float EyeAboveNeck = 0.104545f;
    const float GroundY = 0f;
    const float TargetWorldHeight = 1.84f;
    const float CrouchLeanDeg = 18f;
    const float CrouchHipDrop = 0.15f;
    const float CrouchKneeBend = 22f;
    const float CrouchBlendSpeed = 14f;

    Transform visualRoot;
    Transform motionRoot;
    Transform torso;
    Transform katana;
    Transform headPivot;
    Transform leftArm;
    Transform rightArm;
    Transform leftLeg;
    Transform rightLeg;
    Transform coatBack;
    Transform coatLeft;
    Transform coatRight;
    Renderer[] renderers;
    CharacterController controller;
    PlayerMovement movement;
    PlayerCamera playerCamera;
    readonly List<Mesh> ownedMeshes = new List<Mesh>();
    readonly List<Material> ownedMaterials = new List<Material>();
    Texture2D skinTexture;
    Material bodyMaterial;
    float walkTime;
    float breathTime;
    float crouchBlend;
    float plantedVisualRootY;
    bool crouchTarget;
    bool built;
    bool forcedHidden;

    public Transform CharacterRoot { get { return visualRoot; } }
    public float CrouchBlend { get { return crouchBlend; } }

    public void SetCrouching(bool crouching)
    {
        crouchTarget = crouching;
    }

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

        if (movement != null)
            crouchTarget = movement.IsCrouching;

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
        bodyMaterial = MakeSkinMaterial();

        visualRoot = NewEmpty("CharacterVisual", transform).transform;
        motionRoot = NewEmpty("MotionRoot", visualRoot).transform;

        AttachMesh("Torso", motionRoot, "Models/Player/PlayerTorso", new Vector3(0f, HipY, 0f), Quaternion.identity);
        torso = motionRoot.Find("Torso");

        katana = NewEmpty("Katana", motionRoot).transform;
        katana.localPosition = new Vector3(0f, HipY, 0f);
        AttachMesh("KatanaMesh", katana, "Models/Player/PlayerKatana", Vector3.zero, Quaternion.identity);

        coatBack = NewEmpty("CoatBack", motionRoot).transform;
        coatBack.localPosition = new Vector3(0f, WaistY, 0f);
        AttachMesh("CoatBackMesh", coatBack, "Models/Player/PlayerCoatBack", Vector3.zero, Quaternion.identity);

        coatLeft = NewEmpty("CoatLeft", motionRoot).transform;
        coatLeft.localPosition = new Vector3(0f, WaistY, 0f);
        AttachMesh("CoatLeftMesh", coatLeft, "Models/Player/PlayerCoatLeft", Vector3.zero, Quaternion.identity);

        coatRight = NewEmpty("CoatRight", motionRoot).transform;
        coatRight.localPosition = new Vector3(0f, WaistY, 0f);
        AttachMesh("CoatRightMesh", coatRight, "Models/Player/PlayerCoatRight", Vector3.zero, Quaternion.identity);

        headPivot = NewEmpty("HeadPivot", motionRoot).transform;
        headPivot.localPosition = new Vector3(0f, NeckY, 0f);
        AttachMesh("Head", headPivot, "Models/Player/PlayerHead", Vector3.zero, Quaternion.identity);

        leftArm = NewEmpty("LeftArm", motionRoot).transform;
        leftArm.localPosition = new Vector3(-LeftShoulderX, ShoulderY, 0f);
        leftArm.localRotation = Quaternion.Euler(0f, 0f, 6f);
        AttachMesh("LeftArmMesh", leftArm, "Models/Player/PlayerArmLeft", Vector3.zero, Quaternion.identity);

        rightArm = NewEmpty("RightArm", motionRoot).transform;
        rightArm.localPosition = new Vector3(RightShoulderX, ShoulderY, 0f);
        rightArm.localRotation = Quaternion.Euler(0f, 0f, -6f);
        AttachMesh("RightArmMesh", rightArm, "Models/Player/PlayerArmRight", Vector3.zero, Quaternion.identity);

        leftLeg = NewEmpty("LeftLeg", motionRoot).transform;
        leftLeg.localPosition = new Vector3(-LeftHipX, HipY, 0f);
        AttachMesh("LeftLegMesh", leftLeg, "Models/Player/PlayerLegLeft", Vector3.zero, Quaternion.identity);

        rightLeg = NewEmpty("RightLeg", motionRoot).transform;
        rightLeg.localPosition = new Vector3(RightHipX, HipY, 0f);
        AttachMesh("RightLegMesh", rightLeg, "Models/Player/PlayerLegRight", Vector3.zero, Quaternion.identity);

        renderers = visualRoot.GetComponentsInChildren<Renderer>(true);
        PlantFeetAndFitCamera();
        built = true;
    }

    void PlantFeetAndFitCamera()
    {
        visualRoot.localPosition = Vector3.zero;
        visualRoot.localScale = Vector3.one;

        float minY;
        float maxY;
        if (!TryMeasureLocalHeight(out minY, out maxY))
        {
            minY = -1.0f * FitScale;
            maxY = minY + (TargetWorldHeight / Mathf.Max(0.0001f, transform.lossyScale.y));
        }

        float scaleY = Mathf.Max(0.0001f, transform.lossyScale.y);
        float desiredFeetLocalY = (GroundY - transform.position.y) / scaleY;
        visualRoot.localPosition = new Vector3(0f, desiredFeetLocalY - minY, 0f);
        plantedVisualRootY = visualRoot.localPosition.y;

        if (playerCamera == null)
            playerCamera = GetComponent<PlayerCamera>();
        if (playerCamera != null && headPivot != null)
        {
            Vector3 eyeWorld = headPivot.TransformPoint(new Vector3(0f, EyeAboveNeck, 0.04f));
            playerCamera.eyeLocalY = transform.InverseTransformPoint(eyeWorld).y;
        }
    }

    bool TryMeasureLocalHeight(out float minY, out float maxY)
    {
        minY = float.PositiveInfinity;
        maxY = float.NegativeInfinity;
        bool any = false;

        MeshFilter[] filters = visualRoot.GetComponentsInChildren<MeshFilter>(true);
        for (int i = 0; i < filters.Length; i++)
        {
            MeshFilter filter = filters[i];
            if (filter == null || filter.sharedMesh == null) continue;
            Mesh mesh = filter.sharedMesh;
            if (!mesh.isReadable) continue;

            Vector3[] verts = mesh.vertices;
            for (int v = 0; v < verts.Length; v++)
            {
                Vector3 local = transform.InverseTransformPoint(filter.transform.TransformPoint(verts[v]));
                if (local.y < minY) minY = local.y;
                if (local.y > maxY) maxY = local.y;
                any = true;
            }
        }

        return any && maxY > minY;
    }

    void AttachMesh(string name, Transform parent, string resourcePath, Vector3 localPos, Quaternion localRot)
    {
        Mesh mesh = LoadMesh(resourcePath);
        GameObject go = NewEmpty(name, parent);
        go.transform.localPosition = localPos;
        go.transform.localRotation = localRot;
        MeshFilter filter = go.AddComponent<MeshFilter>();
        filter.sharedMesh = mesh;
        MeshRenderer renderer = go.AddComponent<MeshRenderer>();
        renderer.sharedMaterial = bodyMaterial;
        renderer.shadowCastingMode = ShadowCastingMode.On;
        renderer.receiveShadows = true;
    }

    Mesh LoadMesh(string path)
    {
        Mesh mesh = Resources.Load<Mesh>(path);
        if (mesh == null)
        {
            GameObject prefab = Resources.Load<GameObject>(path);
            if (prefab != null)
            {
                MeshFilter filter = prefab.GetComponentInChildren<MeshFilter>();
                if (filter != null && filter.sharedMesh != null)
                    mesh = filter.sharedMesh;
            }
        }

        if (mesh == null)
        {
            Mesh[] nested = Resources.LoadAll<Mesh>(path);
            if (nested != null)
            {
                for (int i = 0; i < nested.Length; i++)
                {
                    if (nested[i] != null)
                    {
                        mesh = nested[i];
                        break;
                    }
                }
            }
        }

        if (mesh == null)
        {
            Debug.LogError("PlayerVisual missing mesh at Resources/" + path);
            return new Mesh { name = path + "_Missing" };
        }

        Mesh repaired = RepairImportedObjMesh(mesh);
        ownedMeshes.Add(repaired);
        return repaired;
    }

    // Unity's OBJ importer negates X and can leave triangle winding facing inward
    // after the right-handed to left-handed conversion. Restore authored left/right
    // and force every triangle to face along its outward vertex normal.
    static Mesh RepairImportedObjMesh(Mesh source)
    {
        Mesh mesh = Instantiate(source);
        mesh.name = source.name;

        Vector3[] verts = mesh.vertices;
        Vector3[] norms = mesh.normals;
        int[] tris = mesh.triangles;

        for (int i = 0; i < verts.Length; i++)
            verts[i].x = -verts[i].x;

        if (norms != null && norms.Length == verts.Length)
        {
            for (int i = 0; i < norms.Length; i++)
                norms[i].x = -norms[i].x;
        }

        for (int i = 0; i + 2 < tris.Length; i += 3)
        {
            int tmp = tris[i + 1];
            tris[i + 1] = tris[i + 2];
            tris[i + 2] = tmp;
        }

        if (norms != null && norms.Length == verts.Length)
        {
            for (int i = 0; i + 2 < tris.Length; i += 3)
            {
                int i0 = tris[i];
                int i1 = tris[i + 1];
                int i2 = tris[i + 2];
                Vector3 geom = Vector3.Cross(verts[i1] - verts[i0], verts[i2] - verts[i0]);
                Vector3 outward = norms[i0] + norms[i1] + norms[i2];
                if (Vector3.Dot(geom, outward) < 0f)
                {
                    tris[i + 1] = i2;
                    tris[i + 2] = i1;
                }
            }
            mesh.normals = norms;
        }

        mesh.vertices = verts;
        mesh.triangles = tris;
        mesh.RecalculateBounds();
        return mesh;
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

    Material MakeSkinMaterial()
    {
        Shader shader = Shader.Find("Universal Render Pipeline/Lit");
        if (shader == null)
            shader = Shader.Find("Universal Render Pipeline/Simple Lit");
        if (shader == null)
            shader = Shader.Find("Standard");
        if (shader == null)
            shader = Shader.Find("Diffuse");

        Material mat = new Material(shader != null ? shader : Shader.Find("Sprites/Default"));
        mat.name = "PlayerSkinBody";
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

        // Sculpted OBJ parts are closed solid meshes, so the skin stays fully opaque.
        if (mat.HasProperty("_AlphaClip"))
            mat.SetFloat("_AlphaClip", 0f);
        if (mat.HasProperty("_Cutoff"))
            mat.SetFloat("_Cutoff", 0.5f);
        if (mat.HasProperty("_Mode"))
            mat.SetFloat("_Mode", 0f);
        if (mat.HasProperty("_Surface"))
            mat.SetFloat("_Surface", 0f);
        if (mat.HasProperty("_ZWrite"))
            mat.SetFloat("_ZWrite", 1f);
        if (mat.HasProperty("_AlphaToMask"))
            mat.SetFloat("_AlphaToMask", 0f);
        if (mat.HasProperty("_SrcBlend"))
            mat.SetFloat("_SrcBlend", 1f);
        if (mat.HasProperty("_DstBlend"))
            mat.SetFloat("_DstBlend", 0f);
        mat.DisableKeyword("_ALPHATEST_ON");
        mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
        mat.DisableKeyword("_ALPHAPREMULTIPLY_ON");
        mat.DisableKeyword("_ALPHABLEND_ON");
        mat.SetOverrideTag("RenderType", "Opaque");
        mat.renderQueue = (int)RenderQueue.Geometry;

        if (mat.HasProperty("_Cull"))
            mat.SetFloat("_Cull", 2f);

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

        float crouchT = 1f - Mathf.Exp(-CrouchBlendSpeed * Time.deltaTime);
        crouchBlend = Mathf.Lerp(crouchBlend, crouchTarget ? 1f : 0f, crouchT);
        if (Mathf.Abs(crouchBlend - (crouchTarget ? 1f : 0f)) < 0.001f)
            crouchBlend = crouchTarget ? 1f : 0f;

        bool walking = planarSpeed > 0.15f && !Inventory.IsOpen;
        float gait = walking ? Mathf.Lerp(1f, 0.55f, crouchBlend) : 1f;
        if (walking)
            walkTime += Time.deltaTime * walkCycleSpeed * Mathf.Clamp(planarSpeed / 5f, 0.55f, 1.6f) * gait;
        else
            walkTime += Time.deltaTime * 1.6f;

        breathTime += Time.deltaTime * idleBreath;

        float swing;
        if (walking)
            swing = Mathf.Sin(walkTime) * walkSwing * Mathf.Clamp01(planarSpeed / 4.5f) * gait;
        else
            swing = Mathf.Sin(walkTime) * idleSway * Mathf.Lerp(1f, 0.35f, crouchBlend);

        float lean = CrouchLeanDeg * crouchBlend;
        float hipDrop = CrouchHipDrop * crouchBlend;
        float knee = CrouchKneeBend * crouchBlend;
        float damp = 1f - Mathf.Exp(-12f * Time.deltaTime);

        if (leftArm != null)
        {
            leftArm.localPosition = new Vector3(-LeftShoulderX, ShoulderY - hipDrop, hipDrop * 0.35f);
            leftArm.localRotation = Quaternion.Slerp(leftArm.localRotation, Quaternion.Euler(swing + lean * 0.35f, 0f, 6f), damp);
        }
        if (rightArm != null)
        {
            rightArm.localPosition = new Vector3(RightShoulderX, ShoulderY - hipDrop, hipDrop * 0.35f);
            rightArm.localRotation = Quaternion.Slerp(rightArm.localRotation, Quaternion.Euler(-swing + lean * 0.35f, 0f, -6f), damp);
        }
        if (leftLeg != null)
        {
            leftLeg.localPosition = new Vector3(-LeftHipX, HipY - hipDrop, 0f);
            leftLeg.localRotation = Quaternion.Slerp(leftLeg.localRotation, Quaternion.Euler(-swing * 0.85f + knee, 0f, 0f), damp);
        }
        if (rightLeg != null)
        {
            rightLeg.localPosition = new Vector3(RightHipX, HipY - hipDrop, 0f);
            rightLeg.localRotation = Quaternion.Slerp(rightLeg.localRotation, Quaternion.Euler(swing * 0.85f + knee, 0f, 0f), damp);
        }

        if (torso != null)
        {
            torso.localPosition = new Vector3(0f, HipY - hipDrop, 0f);
            torso.localRotation = Quaternion.Slerp(torso.localRotation, Quaternion.Euler(lean, 0f, 0f), damp);
        }
        if (katana != null)
        {
            katana.localPosition = new Vector3(0f, HipY - hipDrop, 0f);
            katana.localRotation = Quaternion.Slerp(katana.localRotation, Quaternion.Euler(lean, 0f, 0f), damp);
        }

        float sway = walking
            ? Mathf.Sin(walkTime) * coatSway * Mathf.Clamp01(planarSpeed / 4.5f)
            : Mathf.Sin(breathTime * 0.85f) * 2.4f;
        float lift = walking ? Mathf.Abs(Mathf.Sin(walkTime)) * 3.5f : Mathf.Sin(breathTime) * 0.8f;
        SwayCoat(coatBack, lean + lift + Mathf.Abs(sway) * 0.15f, sway * 0.35f, damp, hipDrop);
        SwayCoat(coatLeft, lean + lift * 0.7f, sway * 0.55f - 2f, damp, hipDrop);
        SwayCoat(coatRight, lean + lift * 0.7f, sway * 0.55f + 2f, damp, hipDrop);

        if (motionRoot != null)
        {
            float breath = Mathf.Sin(breathTime) * (walking ? 0.003f : 0.005f);
            motionRoot.localPosition = new Vector3(0f, breath, 0f);
            float squash = 1f + Mathf.Sin(breathTime) * 0.004f;
            motionRoot.localScale = new Vector3(1f, squash, 1f);
        }

        float pitch = movement != null ? movement.LookPitch : 0f;
        if (headPivot != null)
        {
            headPivot.localPosition = new Vector3(0f, NeckY - hipDrop, hipDrop * 0.55f);
            Quaternion target = Quaternion.Euler(pitch - lean * 0.55f, 0f, 0f);
            headPivot.localRotation = Quaternion.Slerp(headPivot.localRotation, target, 1f - Mathf.Exp(-14f * Time.deltaTime));
        }

        KeepBootsPlanted();
    }

    void KeepBootsPlanted()
    {
        if (visualRoot == null) return;

        visualRoot.localPosition = new Vector3(0f, plantedVisualRootY, 0f);
        if (crouchBlend <= 0.001f)
            return;

        float minWorldY;
        if (!TryMeasureBootMinWorldY(out minWorldY))
            return;

        float scaleY = Mathf.Max(0.0001f, transform.lossyScale.y);
        visualRoot.localPosition = new Vector3(0f, plantedVisualRootY + (GroundY - minWorldY) / scaleY, 0f);
    }

    bool TryMeasureBootMinWorldY(out float minWorldY)
    {
        minWorldY = float.PositiveInfinity;
        bool any = false;
        Transform[] legs = { leftLeg, rightLeg };
        for (int i = 0; i < legs.Length; i++)
        {
            if (legs[i] == null) continue;
            MeshFilter[] filters = legs[i].GetComponentsInChildren<MeshFilter>(true);
            for (int f = 0; f < filters.Length; f++)
            {
                MeshFilter filter = filters[f];
                if (filter == null || filter.sharedMesh == null || !filter.sharedMesh.isReadable) continue;
                Vector3[] verts = filter.sharedMesh.vertices;
                for (int v = 0; v < verts.Length; v++)
                {
                    float y = filter.transform.TransformPoint(verts[v]).y;
                    if (y < minWorldY) minWorldY = y;
                    any = true;
                }
            }
        }
        return any;
    }

    static void SwayCoat(Transform tail, float pitch, float roll, float damp, float hipDrop)
    {
        if (tail == null) return;
        tail.localPosition = new Vector3(0f, WaistY - hipDrop, 0f);
        Quaternion target = Quaternion.Euler(pitch, 0f, roll);
        tail.localRotation = Quaternion.Slerp(tail.localRotation, target, damp);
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
}
