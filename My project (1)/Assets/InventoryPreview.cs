using UnityEngine;
using UnityEngine.UI;

// Off-screen clone + RenderTexture camera for the inventory avatar box.
// The live PlayerVisual stays on its normal first-person hide path.
[DefaultExecutionOrder(50)]
public class InventoryPreview : MonoBehaviour
{
    public const int PreviewLayer = 8;

    const int TextureWidth = 256;
    const int TextureHeight = 448;
    static readonly Vector3 StageOrigin = new Vector3(0f, -240f, 0f);

    RawImage targetImage;
    GameObject fallbackRoot;
    Camera previewCamera;
    RenderTexture renderTexture;
    Transform stage;
    Transform cloneRoot;
    Transform sourceRoot;
    Light previewLight;
    bool showing;
    bool built;

    public void Bind(RawImage image, GameObject fallback)
    {
        targetImage = image;
        fallbackRoot = fallback;
        EnsureBuilt();
        SetVisible(false);
    }

    public void SetVisible(bool visible)
    {
        showing = visible;
        EnsureBuilt();

        if (previewCamera != null)
            previewCamera.enabled = visible;

        if (stage != null)
            stage.gameObject.SetActive(visible);

        if (!visible)
        {
            ShowFallback(false);
            if (targetImage != null)
                targetImage.enabled = false;
            return;
        }

        ExcludePreviewLayerFromWorldCameras();
        RefreshAvatar();
    }

    void LateUpdate()
    {
        if (!showing) return;
        ExcludePreviewLayerFromWorldCameras();
        RefreshAvatar();
        SyncClonePose();
    }

    void OnDestroy()
    {
        if (previewCamera != null)
            previewCamera.targetTexture = null;

        if (renderTexture != null)
        {
            renderTexture.Release();
            Destroy(renderTexture);
            renderTexture = null;
        }

        if (stage != null)
            Destroy(stage.gameObject);
    }

    void EnsureBuilt()
    {
        if (built) return;

        GameObject stageGo = new GameObject("InventoryPreviewStage");
        stage = stageGo.transform;
        stage.position = StageOrigin;
        stage.rotation = Quaternion.identity;
        stageGo.SetActive(false);

        GameObject lightGo = new GameObject("InventoryPreviewLight");
        lightGo.transform.SetParent(stage, false);
        lightGo.transform.localRotation = Quaternion.Euler(28f, 160f, 0f);
        previewLight = lightGo.AddComponent<Light>();
        previewLight.type = LightType.Directional;
        previewLight.color = new Color(1f, 0.97f, 0.92f, 1f);
        previewLight.intensity = 1.15f;
        previewLight.cullingMask = 1 << PreviewLayer;
        previewLight.shadows = LightShadows.None;

        GameObject fillGo = new GameObject("InventoryPreviewFill");
        fillGo.transform.SetParent(stage, false);
        fillGo.transform.localRotation = Quaternion.Euler(10f, 18f, 0f);
        Light previewFill = fillGo.AddComponent<Light>();
        previewFill.type = LightType.Directional;
        previewFill.color = new Color(0.74f, 0.82f, 0.96f, 1f);
        previewFill.intensity = 0.48f;
        previewFill.cullingMask = 1 << PreviewLayer;
        previewFill.shadows = LightShadows.None;

        renderTexture = new RenderTexture(TextureWidth, TextureHeight, 16, RenderTextureFormat.ARGB32);
        renderTexture.name = "InventoryPreviewRT";
        renderTexture.antiAliasing = 2;
        renderTexture.Create();

        GameObject cameraGo = new GameObject("InventoryPreviewCamera");
        cameraGo.transform.SetParent(stage, false);
        cameraGo.transform.localPosition = new Vector3(0f, 0.02f, 2.42f);
        cameraGo.transform.localRotation = Quaternion.Euler(4f, 180f, 0f);
        cameraGo.tag = "Untagged";
        cameraGo.layer = PreviewLayer;

        previewCamera = cameraGo.AddComponent<Camera>();
        previewCamera.enabled = false;
        previewCamera.clearFlags = CameraClearFlags.SolidColor;
        previewCamera.backgroundColor = new Color(0.10f, 0.11f, 0.13f, 1f);
        previewCamera.cullingMask = 1 << PreviewLayer;
        previewCamera.orthographic = true;
        previewCamera.orthographicSize = 1.18f;
        previewCamera.nearClipPlane = 0.05f;
        previewCamera.farClipPlane = 6f;
        previewCamera.depth = -20f;
        previewCamera.allowHDR = false;
        previewCamera.allowMSAA = true;
        previewCamera.targetTexture = renderTexture;
        previewCamera.stereoTargetEye = StereoTargetEyeMask.None;

        AudioListener listener = cameraGo.GetComponent<AudioListener>();
        if (listener != null)
            Destroy(listener);

        if (targetImage != null)
        {
            targetImage.texture = renderTexture;
            targetImage.raycastTarget = false;
            targetImage.color = Color.white;
        }

        built = true;
    }

    void RefreshAvatar()
    {
        PlayerVisual visual = FindFirstObjectByType<PlayerVisual>();
        Transform root = visual != null ? visual.CharacterRoot : null;
        if (root == null)
        {
            PlayerMovement player = FindFirstObjectByType<PlayerMovement>();
            if (player != null)
                root = player.transform.Find("CharacterVisual");
        }

        if (root == null)
        {
            ShowFallback(true);
            if (targetImage != null)
                targetImage.enabled = false;
            return;
        }

        if (cloneRoot == null || sourceRoot != root)
            RebuildClone(root);
        else
            SetLayerRecursively(cloneRoot, PreviewLayer);

        ShowFallback(false);
        if (targetImage != null)
        {
            targetImage.texture = renderTexture;
            targetImage.enabled = true;
        }
    }

    void RebuildClone(Transform root)
    {
        sourceRoot = root;
        if (cloneRoot != null)
            Destroy(cloneRoot.gameObject);

        GameObject clone = Instantiate(root.gameObject, stage);
        clone.name = "InventoryPreviewAvatar";
        cloneRoot = clone.transform;
        cloneRoot.localPosition = Vector3.zero;
        cloneRoot.localRotation = Quaternion.identity;
        cloneRoot.localScale = Vector3.one;

        SetLayerRecursively(cloneRoot, PreviewLayer);
        PrepareCloneRenderers(cloneRoot);
        StripCloneGameplay(clone);
    }

    void SyncClonePose()
    {
        if (sourceRoot == null || cloneRoot == null) return;
        CopyLocalPose(sourceRoot, cloneRoot, true);
        SetLayerRecursively(cloneRoot, PreviewLayer);
        PrepareCloneRenderers(cloneRoot);
    }

    static void CopyLocalPose(Transform source, Transform clone, bool skipRootTransform)
    {
        if (source == null || clone == null) return;

        if (!skipRootTransform)
        {
            clone.localPosition = source.localPosition;
            clone.localRotation = source.localRotation;
            clone.localScale = source.localScale;
        }

        int count = Mathf.Min(source.childCount, clone.childCount);
        for (int i = 0; i < count; i++)
            CopyLocalPose(source.GetChild(i), clone.GetChild(i), false);
    }

    static void PrepareCloneRenderers(Transform root)
    {
        Renderer[] renderers = root.GetComponentsInChildren<Renderer>(true);
        for (int i = 0; i < renderers.Length; i++)
        {
            if (renderers[i] == null) continue;
            renderers[i].enabled = true;
            renderers[i].shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderers[i].receiveShadows = false;
        }
    }

    static void StripCloneGameplay(GameObject clone)
    {
        Collider[] colliders = clone.GetComponentsInChildren<Collider>(true);
        for (int i = 0; i < colliders.Length; i++)
        {
            if (colliders[i] != null)
                Destroy(colliders[i]);
        }
    }

    static void SetLayerRecursively(Transform root, int layer)
    {
        root.gameObject.layer = layer;
        for (int i = 0; i < root.childCount; i++)
            SetLayerRecursively(root.GetChild(i), layer);
    }

    void ShowFallback(bool show)
    {
        if (fallbackRoot != null)
            fallbackRoot.SetActive(show);
    }

    void ExcludePreviewLayerFromWorldCameras()
    {
        Camera[] cameras = Camera.allCameras;
        int previewBit = 1 << PreviewLayer;
        for (int i = 0; i < cameras.Length; i++)
        {
            Camera cam = cameras[i];
            if (cam == null || cam == previewCamera) continue;
            if (cam.targetTexture == renderTexture) continue;
            cam.cullingMask &= ~previewBit;
        }

        Camera main = Camera.main;
        if (main != null && main != previewCamera)
            main.cullingMask &= ~previewBit;
    }
}
