
using UnityEngine;
using UnityEngine.Experimental.U2D.Animation;
using UnityEngine.UI;

public class blacksmithSetup : MonoBehaviour
{
    public SpriteLibraryAsset spriteLibrary;
    public GameObject characterRoot;

    void Start()
    {
        SetupCharacter();
    }

    void SetupCharacter()
    {
        if (spriteLibrary == null)
        {
            Debug.LogWarning("SpriteLibrary not assigned for blacksmith");
            return;
        }

        SpriteLibrary library = characterRoot.AddComponent<SpriteLibrary>();
        library.spriteLibraryAsset = spriteLibrary;

        var categoryGroup = characterRoot.GetComponent<SpriteLibraryGroup>();
        if (categoryGroup == null)
        {
            categoryGroup = characterRoot.AddComponent<SpriteLibraryGroup>();
        }

        Debug.Log("blacksmith setup complete");
    }

    public void SetCategory(string category, string label)
    {
        if (spriteLibrary != null)
        {
            spriteLibrary.GetCategoryLabelNames(category);
        }
    }
}
