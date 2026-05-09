using UnityEngine;
using UnityEngine.Experimental.U2D.Animation;


public class master_warriorSkeleton : MonoBehaviour
{
    public Transform torso;
    public Transform head;
    public Transform upper_arm_left;
    public Transform upper_arm_right;
    public Transform lower_arm_left;
    public Transform lower_arm_right;
    public Transform hand_left;
    public Transform hand_right;
    public Transform thigh_left;
    public Transform thigh_right;
    public Transform leg_left;
    public Transform leg_right;
    public Transform foot_left;
    public Transform foot_right;

    void Start()
    {
        InitializeBones();
    }

    void InitializeBones()
    {
        // Bone initialization done by Unity's SpriteSkin
    }

}